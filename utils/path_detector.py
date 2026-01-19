"""Auto-detection utilities for required build tools"""

import os
import subprocess
import winreg
from pathlib import Path
from typing import Optional, List, Dict


class PathDetector:
    """Detects installation paths of build tools"""
    
    @staticmethod
    def detect_msvc_paths() -> List[Dict[str, str]]:
        """
        Detect all installed MSVC versions
        
        Returns:
            List of dicts with 'path', 'version', and 'edition' keys
        """
        msvc_installations = []
        
        # Visual Studio installation paths
        base_paths = [
            r"C:\Program Files\Microsoft Visual Studio",
            r"C:\Program Files (x86)\Microsoft Visual Studio"
        ]
        
        # Version years to check
        years = ['2026', '2022', '2019', '2017', '2015']
        # Editions to check
        editions = ['Community', 'Professional', 'Enterprise', 'BuildTools']
        
        for base_path in base_paths:
            if not os.path.exists(base_path):
                continue
                
            for year in years:
                for edition in editions:
                    vcvars_path = os.path.join(
                        base_path,
                        year,
                        edition,
                        'VC',
                        'Auxiliary',
                        'Build',
                        'vcvars64.bat'
                    )
                    
                    if os.path.exists(vcvars_path):
                        msvc_installations.append({
                            'path': vcvars_path,
                            'version': year,
                            'edition': edition
                        })
        
        return msvc_installations
    
    @staticmethod
    def detect_cuda_toolkit() -> Optional[Dict[str, str]]:
        """
        Detect NVIDIA CUDA Toolkit installation
        
        Returns:
            Dict with 'path' and 'version' keys, or None if not found
        """
        # Check environment variable first
        cuda_path = os.environ.get('CUDA_PATH')
        if cuda_path and os.path.exists(cuda_path):
            nvcc_path = os.path.join(cuda_path, 'bin', 'nvcc.exe')
            if os.path.exists(nvcc_path):
                version = PathDetector._get_cuda_version(nvcc_path)
                return {'path': cuda_path, 'version': version}
        
        # Search in common installation directory
        base_path = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA"
        if os.path.exists(base_path):
            # Find all version directories
            cuda_dirs = [d for d in os.listdir(base_path) if d.startswith('v')]
            cuda_dirs.sort(reverse=True)  # Latest version first
            
            for cuda_dir in cuda_dirs:
                cuda_path = os.path.join(base_path, cuda_dir)
                nvcc_path = os.path.join(cuda_path, 'bin', 'nvcc.exe')
                
                if os.path.exists(nvcc_path):
                    version = PathDetector._get_cuda_version(nvcc_path)
                    return {'path': cuda_path, 'version': version}
        
        return None
    
    @staticmethod
    def _get_cuda_version(nvcc_path: str) -> str:
        """Get CUDA version from nvcc executable"""
        try:
            result = subprocess.run(
                [nvcc_path, '--version'],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            # Parse version from output (e.g., "release 11.8, V11.8.89")
            for line in result.stdout.split('\n'):
                if 'release' in line.lower():
                    # Extract version number
                    parts = line.split('release')
                    if len(parts) > 1:
                        version = parts[1].strip().split(',')[0].strip()
                        return version
        except Exception:
            pass
        
        return "Unknown"
    
    @staticmethod
    def detect_cmake() -> Optional[Dict[str, str]]:
        """
        Detect CMake installation
        
        Returns:
            Dict with 'path' and 'version' keys, or None if not found
        """
        # Check if cmake is in PATH
        try:
            result = subprocess.run(
                ['cmake', '--version'],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                # Parse version from first line
                first_line = result.stdout.split('\n')[0]
                version = first_line.split('version')[-1].strip() if 'version' in first_line else "Unknown"
                
                # Get full path
                where_result = subprocess.run(
                    ['where', 'cmake'],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                cmake_path = where_result.stdout.split('\n')[0].strip() if where_result.returncode == 0 else 'cmake'
                
                return {'path': cmake_path, 'version': version}
        except Exception:
            pass
        
        # Search in common installation directories
        common_paths = [
            r"C:\Program Files\CMake\bin\cmake.exe",
            r"C:\Program Files (x86)\CMake\bin\cmake.exe",
        ]
        
        for cmake_path in common_paths:
            if os.path.exists(cmake_path):
                try:
                    result = subprocess.run(
                        [cmake_path, '--version'],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    first_line = result.stdout.split('\n')[0]
                    version = first_line.split('version')[-1].strip() if 'version' in first_line else "Unknown"
                    return {'path': cmake_path, 'version': version}
                except Exception:
                    pass
        
        return None
    
    @staticmethod
    def detect_ninja() -> Optional[str]:
        """
        Detect Ninja build system
        
        Returns:
            Path to ninja executable, or None if not found
        """
        # Check if ninja is in PATH
        try:
            result = subprocess.run(
                ['where', 'ninja'],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                ninja_path = result.stdout.split('\n')[0].strip()
                if os.path.exists(ninja_path):
                    return ninja_path
        except Exception:
            pass
        
        # Check in user's AppData (where we auto-download it)
        user_ninja_path = os.path.join(
            os.environ.get('LOCALAPPDATA', ''),
            'GROMACS-Builder',
            'ninja',
            'ninja.exe'
        )
        
        if os.path.exists(user_ninja_path):
            return user_ninja_path
        
        return None
    
    @staticmethod
    def detect_fftw(custom_path: Optional[str] = None) -> Optional[Dict[str, str]]:
        """
        Detect FFTW library installation
        Supports both:
        - FFTW 3.3.5 prebuilt: libfftw3f-3.dll, libfftw3f-3.lib
        - FFTW 3.3.10 from source: bin/fftw3f.dll, lib/fftw3f.lib
        
        Args:
            custom_path: Optional custom path to check first
            
        Returns:
            Dict with 'path', 'version', 'type', and 'has_lib' keys, or None
        """
        paths_to_check = []
        
        # Add custom path first if provided
        if custom_path:
            paths_to_check.append(custom_path)
        
        # Common installation paths
        paths_to_check.extend([
            r"C:\fftw-3.3.5-dll64",
            r"C:\fftw-3.3.10-install",  # For 3.3.10 built from source
            r"C:\fftw-3.3.10-dll64",
            os.path.join(os.environ.get('LOCALAPPDATA', ''), 'GROMACS-Builder', 'fftw', 'fftw-3.3.5-dll64'),
        ])
        
        for fftw_path in paths_to_check:
            if not os.path.exists(fftw_path):
                continue
            
            # Check for FFTW 3.3.10 from source (bin/lib structure)
            bin_dir = os.path.join(fftw_path, 'bin')
            lib_dir = os.path.join(fftw_path, 'lib')
            include_dir = os.path.join(fftw_path, 'include')
            
            if os.path.exists(bin_dir) and os.path.exists(lib_dir):
                # FFTW 3.3.10 structure
                fftw3f_dll = os.path.join(bin_dir, 'fftw3f.dll')
                fftw3f_lib = os.path.join(lib_dir, 'fftw3f.lib')
                
                if os.path.exists(fftw3f_dll):
                    return {
                        'path': fftw_path,
                        'version': '3.3.10',
                        'type': 'built-from-source',
                        'has_lib': os.path.exists(fftw3f_lib),
                        'dll_path': bin_dir,
                        'lib_path': lib_dir,
                        'include_path': include_dir if os.path.exists(include_dir) else lib_dir
                    }
            
            # Check for FFTW 3.3.5 prebuilt (flat structure)
            required_files = ['libfftw3f-3.dll', 'libfftw3f-3.def']
            has_required = all(
                os.path.exists(os.path.join(fftw_path, f)) 
                for f in required_files
            )
            
            if has_required:
                lib_file = os.path.join(fftw_path, 'libfftw3f-3.lib')
                has_lib = os.path.exists(lib_file)
                
                return {
                    'path': fftw_path,
                    'version': '3.3.5',
                    'type': 'prebuilt',
                    'has_lib': has_lib,
                    'dll_path': fftw_path,
                    'lib_path': fftw_path,
                    'include_path': fftw_path
                }
        
        return None
    
    @staticmethod
    def detect_msmpi() -> Optional[dict]:
        """Detect Microsoft MPI installation"""
        try:
            # Check registry
            key_path = r"SOFTWARE\Microsoft\MPI"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                install_root = winreg.QueryValueEx(key, "InstallRoot")[0]
                version = winreg.QueryValueEx(key, "Version")[0]
                mpiexec_path = os.path.join(install_root, "Bin", "mpiexec.exe")
                if os.path.exists(mpiexec_path):
                    return {'path': install_root, 'version': version, 'mpiexec': mpiexec_path}
        except:
            # Check common paths
            for path in [r"C:\Program Files\Microsoft MPI", r"C:\Program Files (x86)\Microsoft MPI"]:
                if os.path.exists(path):
                    mpiexec_path = os.path.join(path, "Bin", "mpiexec.exe")
                    if os.path.exists(mpiexec_path):
                        return {'path': path, 'version': 'Unknown', 'mpiexec': mpiexec_path}
        return None
    
    @staticmethod
    def get_cpu_count() -> int:
        """Get number of logical CPU cores"""
        try:
            return os.cpu_count() or 1
        except Exception:
            return 1
