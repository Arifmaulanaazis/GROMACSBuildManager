"""FFTW builder for building FFTW from source"""

import os
import subprocess
from PySide6.QtCore import QThread, Signal


class FFTWBuilder(QThread):
    """Worker thread for building FFTW from source"""
    
    # Signals
    log_message = Signal(str)
    progress_update = Signal(int, int)  # current step, total steps
    build_complete = Signal(str)  # install path
    build_error = Signal(str)
    
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.should_stop = False
    
    def run(self):
        """Execute FFTW build"""
        try:
            total_steps = 2 if self.config['build_both_precision'] else 1
            current_step = 0
            
            self.log_message.emit("Starting FFTW build...")
            self.log_message.emit("=" * 60)
            
            # Build double precision
            if self.config['build_double']:
                current_step += 1
                self.log_message.emit(f"\n[Step {current_step}/{total_steps}] Building DOUBLE precision")
                self.log_message.emit("-" * 60)
                self.progress_update.emit(current_step, total_steps)
                
                if not self._build_precision('double'):
                    self.build_error.emit("Failed to build double precision")
                    return
            
            # Build single precision
            if self.config['build_single']:
                current_step += 1
                self.log_message.emit(f"\n[Step {current_step}/{total_steps}] Building SINGLE precision")
                self.log_message.emit("-" * 60)
                self.progress_update.emit(current_step, total_steps)
                
                if not self._build_precision('float'):
                    self.build_error.emit("Failed to build single precision")
                    return
            
            self.log_message.emit("\n" + "=" * 60)
            self.log_message.emit("FFTW BUILD COMPLETED SUCCESSFULLY")
            self.log_message.emit(f"Installation directory: {self.config['install_dir']}")
            self.log_message.emit("=" * 60)
            
            self.build_complete.emit(self.config['install_dir'])
            
        except Exception as e:
            self.build_error.emit(f"Build error: {str(e)}")
    
    def _build_precision(self, precision: str) -> bool:
        """Build specific precision"""
        try:
            # Create build directory
            build_type = 'double' if precision == 'double' else 'float'
            build_dir = os.path.join(self.config['build_dir'], build_type)
            os.makedirs(build_dir, exist_ok=True)
            
            # Build CMake command
            cmake_cmd = [
                'cmake',
                self.config['source_dir'],
                '-G', 'Ninja',
                '-DCMAKE_BUILD_TYPE=Release',
                '-DCMAKE_C_COMPILER=cl',
                '-DBUILD_SHARED_LIBS=ON',
                '-DCMAKE_POLICY_VERSION_MINIMUM=3.5',  # Fix for newer CMake versions
                f'-DCMAKE_INSTALL_PREFIX={self.config["install_dir"]}',
            ]
            
            # Precision
            if precision == 'float':
                cmake_cmd.append('-DENABLE_FLOAT=ON')
            else:
                cmake_cmd.append('-DENABLE_FLOAT=OFF')
            
            # Threading
            if self.config.get('enable_threads', False):
                cmake_cmd.append('-DENABLE_THREADS=ON')
            else:
                cmake_cmd.append('-DENABLE_THREADS=OFF')
            
            # SIMD options
            if self.config.get('enable_sse2', True):
                cmake_cmd.append('-DENABLE_SSE2=ON')
            if self.config.get('enable_avx', True):
                cmake_cmd.append('-DENABLE_AVX=ON')
            if self.config.get('enable_avx2', True):
                cmake_cmd.append('-DENABLE_AVX2=ON')
            
            # Create batch script
            batch_script = f'''@echo off
call "{self.config['msvc_path']}"
cd /d "{build_dir}"
{' '.join(f'"{arg}"' if ' ' in arg else arg for arg in cmake_cmd)}
if errorlevel 1 exit /b 1

ninja
if errorlevel 1 exit /b 1

ninja install
if errorlevel 1 exit /b 1
'''
            
            batch_file = os.path.join(build_dir, 'build.bat')
            with open(batch_file, 'w') as f:
                f.write(batch_script)
            
            # Execute build
            self.log_message.emit(f"Configuring with CMake...")
            self.log_message.emit(f"Building in: {build_dir}")
            
            process = subprocess.Popen(
                batch_file,
                cwd=build_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            # Read output
            for line in process.stdout:
                if self.should_stop:
                    process.terminate()
                    return False
                
                line = line.rstrip()
                if line:
                    self.log_message.emit(line)
            
            process.wait()
            
            return process.returncode == 0
            
        except Exception as e:
            self.log_message.emit(f"ERROR: {str(e)}")
            return False
    
    def stop(self):
        """Stop the build"""
        self.should_stop = True
