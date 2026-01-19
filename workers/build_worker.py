"""Build worker for executing GROMACS builds in background thread"""

import os
import subprocess
from typing import Optional, List
from PySide6.QtCore import QThread, Signal

from models.build_config import BuildConfig, SourceConfig


class BuildWorker(QThread):
    """Worker thread for executing builds"""
    
    # Signals
    log_message = Signal(str)
    progress_update = Signal(int, int)  # current, total
    build_started = Signal(str)  # build description
    build_completed = Signal(str, bool)  # build description, success
    all_builds_completed = Signal(bool)  # all successful
    error_occurred = Signal(str)
    
    def __init__(self, config: BuildConfig):
        super().__init__()
        self.config = config
        self.should_stop = False
        self.is_paused = False
    
    def run(self):
        """Execute all builds"""
        try:
            # Get all build combinations
            combinations = self.config.get_build_combinations()
            total_builds = len(combinations)
            
            if total_builds == 0:
                self.error_occurred.emit("No builds configured")
                return
            
            self.log_message.emit(f"Starting {total_builds} build(s)")
            self.log_message.emit("=" * 60)
            
            all_successful = True
            
            for idx, (source, mode, simd) in enumerate(combinations, 1):
                if self.should_stop:
                    self.log_message.emit("Build process stopped by user")
                    break
                
                # Wait if paused
                while self.is_paused and not self.should_stop:
                    self.msleep(100)
                
                if self.should_stop:
                    break
                
                # Build description
                build_desc = f"{source.version} - {mode} - {simd}"
                self.build_started.emit(build_desc)
                self.log_message.emit(f"\n[{idx}/{total_builds}] Building: {build_desc}")
                self.log_message.emit("-" * 60)
                
                # Execute build
                success = self._execute_single_build(source, mode, simd)
                
                # Update progress
                self.progress_update.emit(idx, total_builds)
                self.build_completed.emit(build_desc, success)
                
                if not success:
                    all_successful = False
                    self.log_message.emit(f"Build FAILED: {build_desc}")
                else:
                    self.log_message.emit(f"Build COMPLETED: {build_desc}")
            
            # Final status
            self.log_message.emit("\n" + "=" * 60)
            if all_successful:
                self.log_message.emit("ALL BUILDS COMPLETED SUCCESSFULLY")
            else:
                self.log_message.emit("SOME BUILDS FAILED")
            self.log_message.emit("=" * 60)
            
            self.all_builds_completed.emit(all_successful)
            
        except Exception as e:
            self.error_occurred.emit(f"Fatal error: {str(e)}")
    
    def _execute_single_build(
        self,
        source: SourceConfig,
        mode: str,
        simd: str
    ) -> bool:
        """
        Execute a single build configuration
        
        Returns:
            True if successful
        """
        try:
            # Determine build and install directories
            simd_name = simd if simd != 'AUTO' else 'AUTO'
            build_dir = os.path.join(
                source.path,
                f'build_{source.version}_{mode}_{simd_name}'
            )
            
            # Use custom install dir if provided, otherwise auto-generate
            if source.custom_install_dir and source.custom_install_dir.strip():
                # Custom path - replace placeholders
                install_dir = source.custom_install_dir.replace('{mode}', mode).replace('{simd}', simd_name)
            else:
                # Auto-generated path
                install_dir = os.path.join(
                    self.config.install_base_dir,
                    f'gmx_{source.version}_{mode}_{simd_name}'
                )
            
            # Create build directory
            os.makedirs(build_dir, exist_ok=True)
            
            # Step 1: Initialize MSVC environment and run CMake
            if not self._run_cmake(source.path, build_dir, install_dir, mode, simd):
                return False
            
            # Step 2: Build with Ninja
            if not self._run_ninja(build_dir):
                return False
            
            # Step 3: Install
            if not self._run_install(build_dir):
                return False
            
            # Step 4: Post-installation setup
            self._post_install_setup(install_dir, mode == 'CUDA')
            
            self.log_message.emit(f"Installation completed: {install_dir}")
            return True
            
        except Exception as e:
            self.error_occurred.emit(f"Build error: {str(e)}")
            return False
    
    def _run_cmake(
        self,
        source_path: str,
        build_dir: str,
        install_dir: str,
        mode: str,
        simd: str
    ) -> bool:
        """Run CMake configuration"""
        self.log_message.emit("Running CMake configuration...")
        
        # Detect FFTW structure
        fftw_base_path = self.config.fftw_path
        
        # Check if it's FFTW 3.3.10 (bin/lib structure)
        bin_dir = os.path.join(fftw_base_path, 'bin')
        lib_dir = os.path.join(fftw_base_path, 'lib')
        include_dir = os.path.join(fftw_base_path, 'include')
        
        if os.path.exists(bin_dir) and os.path.exists(lib_dir):
            # FFTW 3.3.10 from source
            fftw_include = include_dir if os.path.exists(include_dir) else lib_dir
            fftw_lib = os.path.join(lib_dir, 'fftw3f.lib')
        else:
            # FFTW 3.3.5 prebuilt
            fftw_include = fftw_base_path
            fftw_lib = os.path.join(fftw_base_path, 'libfftw3f-3.lib')
        
        # Build CMake command
        cmake_cmd = [
            self.config.cmake_path,
            source_path,
            '-G', 'Ninja',
            '-DCMAKE_BUILD_TYPE=Release',
            f'-DCMAKE_INSTALL_PREFIX={install_dir}',
            '-DGMX_BUILD_OWN_FFTW=off',
            '-DGMX_FFT_LIBRARY=fftw3',
            '-DBUILD_SHARED_LIBS=off',
            f'-DFFTWF_INCLUDE_DIR={fftw_include}',
            f'-DFFTWF_LIBRARY={fftw_lib}',
        ]
        
        # Add SIMD option (skip for AUTO)
        if simd != 'AUTO':
            cmake_cmd.append(f'-DGMX_SIMD={simd}')
        
        # Add GPU options
        if mode == 'CUDA':
            cmake_cmd.extend([
                '-DGMX_GPU=CUDA',
                f'-DCMAKE_CUDA_ARCHITECTURES={self.config.cuda_architectures}',
                f'-DCUDA_TOOLKIT_ROOT_DIR={self.config.cuda_path}',
            ])
        else:
            cmake_cmd.append('-DGMX_GPU=off')
        
        # Precision setting
        precision = getattr(self.config, 'precision', 'single')
        if precision in ['double', 'both']:
            cmake_cmd.append('-DGMX_DOUBLE=ON')
            self.log_message.emit("Building with DOUBLE precision (GMX_DOUBLE=ON)")
        
        # MPI support
        enable_mpi = getattr(self.config, 'enable_mpi', False)
        if enable_mpi:
            cmake_cmd.append('-DGMX_MPI=ON')
            self.log_message.emit("MPI support enabled (GMX_MPI=ON)")
        
        # Create batch script to initialize MSVC and run CMake
        batch_script = f'''@echo off
call "{self.config.msvc_path}"
cd /d "{build_dir}"
{' '.join(f'"{arg}"' if ' ' in arg else arg for arg in cmake_cmd)}
'''
        
        batch_file = os.path.join(build_dir, 'run_cmake.bat')
        with open(batch_file, 'w') as f:
            f.write(batch_script)
        
        # Execute
        return self._run_command(batch_file, build_dir)
    
    def _run_ninja(self, build_dir: str) -> bool:
        """Run Ninja build"""
        self.log_message.emit(f"Building with Ninja ({self.config.cpu_threads} threads)...")
        
        # Create batch script to run Ninja with MSVC environment
        batch_script = f'''@echo off
call "{self.config.msvc_path}"
cd /d "{build_dir}"
"{self.config.ninja_path}" -j {self.config.cpu_threads}
'''
        
        batch_file = os.path.join(build_dir, 'run_ninja.bat')
        with open(batch_file, 'w') as f:
            f.write(batch_script)
        
        return self._run_command(batch_file, build_dir)
    
    def _run_install(self, build_dir: str) -> bool:
        """Run CMake install"""
        self.log_message.emit("Installing...")
        
        install_cmd = [
            self.config.cmake_path,
            '--install', '.',
            '--config', 'Release'
        ]
        
        # Create batch script
        batch_script = f'''@echo off
call "{self.config.msvc_path}"
cd /d "{build_dir}"
{' '.join(f'"{arg}"' if ' ' in arg else arg for arg in install_cmd)}
'''
        
        batch_file = os.path.join(build_dir, 'run_install.bat')
        with open(batch_file, 'w') as f:
            f.write(batch_script)
        
        return self._run_command(batch_file, build_dir)
    
    def _run_command(self, script_path: str, cwd: str) -> bool:
        """
        Run a command and capture output
        
        Returns:
            True if successful
        """
        try:
            process = subprocess.Popen(
                script_path,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            # Read output line by line
            for line in process.stdout:
                if self.should_stop:
                    process.terminate()
                    return False
                
                line = line.rstrip()
                if line:
                    self.log_message.emit(line)
            
            # Wait for completion
            process.wait()
            
            return process.returncode == 0
            
        except Exception as e:
            self.error_occurred.emit(f"Command execution error: {str(e)}")
            return False
    
    def _post_install_setup(self, install_dir: str, use_cuda: bool) -> bool:
        """
        Post-installation setup: create GMXRC.bat and copy necessary DLLs
        
        Args:
            install_dir: GROMACS installation directory
            use_cuda: Whether CUDA was used in build
            
        Returns:
            True if successful
        """
        try:
            import shutil
            import glob
            
            self.log_message.emit("\n" + "=" * 60)
            self.log_message.emit("POST-INSTALLATION SETUP")
            self.log_message.emit("=" * 60)
            
            # 1. Create GMXRC.bat
            gmxrc_path = os.path.join(install_dir, 'GMXRC.bat')
            gmxrc_content = '''@set "PATH=%~dp0\\bin;%PATH%"
@set "GMXDATA=%~dp0\\share\\gromacs"
@start /b cmd
'''
            
            with open(gmxrc_path, 'w') as f:
                f.write(gmxrc_content)
            self.log_message.emit(f"✓ Created GMXRC.bat in {install_dir}")
            
            # 2. Copy FFTW DLLs to bin directory
            bin_dir = os.path.join(install_dir, 'bin')
            if not os.path.exists(bin_dir):
                os.makedirs(bin_dir)
            
            fftw_path = self.config.fftw_path
            if fftw_path and os.path.exists(fftw_path):
                # Check FFTW structure
                fftw_bin = os.path.join(fftw_path, 'bin')
                
                # Determine which DLLs to copy based on precision
                precision = getattr(self.config, 'precision', 'single')
                dlls_to_copy = []
                
                # Determine FFTW type and DLL locations
                if os.path.exists(fftw_bin):
                    # FFTW 3.3.10 built from source (bin/lib structure)
                    self.log_message.emit(f"Detected FFTW 3.3.10 (built from source), precision: {precision}")
                    
                    # Single precision
                    if precision in ['single', 'both']:
                        fftw3f_dll = os.path.join(fftw_bin, 'fftw3f.dll')
                        if os.path.exists(fftw3f_dll):
                            dlls_to_copy.append(fftw3f_dll)
                    
                    # Double precision
                    if precision in ['double', 'both']:
                        fftw3_dll = os.path.join(fftw_bin, 'fftw3.dll')
                        if os.path.exists(fftw3_dll):
                            dlls_to_copy.append(fftw3_dll)
                    
                else:
                    # FFTW 3.3.5 prebuilt (flat structure)
                    self.log_message.emit(f"Detected FFTW 3.3.5 (prebuilt), precision: {precision}")
                    
                    # Single precision
                    if precision in ['single', 'both']:
                        libfftw3f_dll = os.path.join(fftw_path, 'libfftw3f-3.dll')
                        if os.path.exists(libfftw3f_dll):
                            dlls_to_copy.append(libfftw3f_dll)
                    
                    # Double precision
                    if precision in ['double', 'both']:
                        libfftw3_dll = os.path.join(fftw_path, 'libfftw3-3.dll')
                        if os.path.exists(libfftw3_dll):
                            dlls_to_copy.append(libfftw3_dll)
                
                # Copy FFTW DLLs
                for dll_path in dlls_to_copy:
                    dll_name = os.path.basename(dll_path)
                    dest_path = os.path.join(bin_dir, dll_name)
                    shutil.copy2(dll_path, dest_path)
                    self.log_message.emit(f"✓ Copied {dll_name} to bin/")
            
            # 3. Copy CUDA cuFFT DLL if CUDA build
            if use_cuda and self.config.cuda_path:
                self.log_message.emit("\nCopying CUDA cuFFT library...")
                
                # Find CUDA bin directory
                cuda_bin = os.path.join(self.config.cuda_path, 'bin')
                if not os.path.exists(cuda_bin):
                    # Try alternative path
                    cuda_bin = os.path.join(os.path.dirname(self.config.cuda_path), 'bin')
                
                if os.path.exists(cuda_bin):
                    # Find cufft64_*.dll (NOT cufftw64)
                    cufft_pattern = os.path.join(cuda_bin, 'cufft64_*.dll')
                    cufft_dlls = glob.glob(cufft_pattern)
                    
                    # Filter out cufftw64 (we want cufft64 only)
                    cufft_dlls = [dll for dll in cufft_dlls if 'cufftw64' not in dll.lower()]
                    
                    if cufft_dlls:
                        # Usually there's only one, but take the first if multiple
                        cufft_dll = cufft_dlls[0]
                        dll_name = os.path.basename(cufft_dll)
                        dest_path = os.path.join(bin_dir, dll_name)
                        shutil.copy2(cufft_dll, dest_path)
                        self.log_message.emit(f"✓ Copied {dll_name} to bin/")
                    else:
                        self.log_message.emit("⚠ Warning: cufft64_*.dll not found in CUDA bin directory")
                else:
                    self.log_message.emit(f"⚠ Warning: CUDA bin directory not found: {cuda_bin}")
            
            self.log_message.emit("\n" + "=" * 60)
            self.log_message.emit("POST-INSTALLATION SETUP COMPLETED")
            self.log_message.emit("=" * 60)
            
            return True
            
        except Exception as e:
            self.log_message.emit(f"⚠ Post-installation setup error: {str(e)}")
            return False
    
    def stop(self):
        """Stop the build process"""
        self.should_stop = True
    
    def pause(self):
        """Pause the build process"""
        self.is_paused = True
    
    def resume(self):
        """Resume the build process"""
        self.is_paused = False
