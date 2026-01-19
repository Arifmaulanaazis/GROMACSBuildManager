"""Dependency manager for auto-downloading and setting up build tools"""

import os
import zipfile
import tarfile
import json
import subprocess
from pathlib import Path
from typing import Optional, Callable
import requests


class DependencyManager:
    """Manages automatic downloading and setup of build dependencies"""
    
    def __init__(self):
        self.app_data_dir = os.path.join(
            os.environ.get('LOCALAPPDATA', ''),
            'GROMACS-Builder'
        )
        os.makedirs(self.app_data_dir, exist_ok=True)
    
    def download_ninja(self, progress_callback: Optional[Callable[[int, int], None]] = None) -> str:
        """
        Download Ninja build system from GitHub releases
        
        Args:
            progress_callback: Optional callback(bytes_downloaded, total_bytes)
            
        Returns:
            Path to ninja.exe
        """
        ninja_dir = os.path.join(self.app_data_dir, 'ninja')
        ninja_exe = os.path.join(ninja_dir, 'ninja.exe')
        
        # Return if already exists
        if os.path.exists(ninja_exe):
            return ninja_exe
        
        os.makedirs(ninja_dir, exist_ok=True)
        
        # Get latest release from GitHub API
        api_url = 'https://api.github.com/repos/ninja-build/ninja/releases/latest'
        response = requests.get(api_url, timeout=30)
        response.raise_for_status()
        
        release_data = response.json()
        
        # Find Windows binary
        download_url = None
        for asset in release_data.get('assets', []):
            if 'win' in asset['name'].lower() and asset['name'].endswith('.zip'):
                download_url = asset['browser_download_url']
                break
        
        if not download_url:
            raise Exception("Could not find Ninja Windows binary in latest release")
        
        # Download file
        zip_path = os.path.join(ninja_dir, 'ninja.zip')
        self._download_file(download_url, zip_path, progress_callback)
        
        # Extract
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(ninja_dir)
        
        # Clean up zip file
        os.remove(zip_path)
        
        if not os.path.exists(ninja_exe):
            raise Exception("Ninja.exe not found after extraction")
        
        return ninja_exe
    
    def download_gromacs(
        self, 
        version: str, 
        destination: str,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> str:
        """
        Download GROMACS source code
        
        Args:
            version: GROMACS version (e.g., "2025.1")
            destination: Destination directory for extraction
            progress_callback: Optional callback(bytes_downloaded, total_bytes)
            
        Returns:
            Path to extracted source directory
        """
        download_url = f"https://ftp.gromacs.org/gromacs/gromacs-{version}.tar.gz"
        
        # Create destination directory
        os.makedirs(destination, exist_ok=True)
        
        # Download file
        tar_path = os.path.join(destination, f'gromacs-{version}.tar.gz')
        
        if not os.path.exists(tar_path):
            self._download_file(download_url, tar_path, progress_callback)
        
        # Extract
        extract_dir = os.path.join(destination, f'gromacs-{version}')
        
        if not os.path.exists(extract_dir):
            with tarfile.open(tar_path, 'r:gz') as tar_ref:
                tar_ref.extractall(destination)
        
        # Verify CMakeLists.txt exists
        cmake_file = os.path.join(extract_dir, 'CMakeLists.txt')
        if not os.path.exists(cmake_file):
            raise Exception(f"CMakeLists.txt not found in {extract_dir}")
        
        return extract_dir
    
    def download_fftw(
        self,
        version: str = "3.3.5",
        architecture: str = "64",
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> str:
        """
        Download FFTW library
        
        Args:
            version: FFTW version (e.g., "3.3.5" or "3.3.10")
            architecture: "32" or "64" bit
            progress_callback: Optional callback(bytes_downloaded, total_bytes)
            
        Returns:
            Path to FFTW directory
        """
        fftw_dir = os.path.join(self.app_data_dir, 'fftw')
        arch_suffix = f"dll{architecture}"
        
        # Check if already exists
        fftw_path = os.path.join(fftw_dir, f'fftw-{version}-{arch_suffix}')
        if os.path.exists(fftw_path):
            return fftw_path
        
        os.makedirs(fftw_dir, exist_ok=True)
        
        # Download URL
        download_url = f"https://fftw.org/pub/fftw/fftw-{version}-{arch_suffix}.zip"
        
        # Download file
        zip_path = os.path.join(fftw_dir, f'fftw-{version}-{arch_suffix}.zip')
        self._download_file(download_url, zip_path, progress_callback)
        
        # Extract
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(fftw_path)
        
        # Clean up zip file
        os.remove(zip_path)
        
        return fftw_path
    
    def download_fftw_source(
        self,
        version: str = "3.3.10",
        destination: str = None,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> str:
        """
        Download FFTW source code
        
        Args:
            version: FFTW version (e.g., "3.3.10")
            destination: Destination directory (default: app_data_dir/fftw-src)
            progress_callback: Optional callback(bytes_downloaded, total_bytes)
            
        Returns:
            Path to extracted source directory
        """
        if destination is None:
            destination = os.path.join(self.app_data_dir, 'fftw-src')
        
        os.makedirs(destination, exist_ok=True)
        
        # Download URL
        download_url = f"https://www.fftw.org/fftw-{version}.tar.gz"
        
        # Download file
        tar_path = os.path.join(destination, f'fftw-{version}.tar.gz')
        
        if not os.path.exists(tar_path):
            self._download_file(download_url, tar_path, progress_callback)
        
        # Extract
        import tarfile
        extract_dir = os.path.join(destination, f'fftw-{version}')
        
        if not os.path.exists(extract_dir):
            with tarfile.open(tar_path, 'r:gz') as tar_ref:
                tar_ref.extractall(destination)
        
        # Verify CMakeLists.txt exists
        cmake_file = os.path.join(extract_dir, 'CMakeLists.txt')
        if not os.path.exists(cmake_file):
            raise Exception(f"CMakeLists.txt not found in {extract_dir}")
        
        return extract_dir
    
    def generate_fftw_lib(
        self,
        fftw_path: str,
        msvc_vcvars_path: str,
        progress_callback: Optional[Callable[[str], None]] = None
    ) -> bool:
        """
        Generate .lib files from .def files using MSVC lib.exe
        
        Args:
            fftw_path: Path to FFTW directory
            msvc_vcvars_path: Path to vcvars64.bat
            progress_callback: Optional callback(status_message)
            
        Returns:
            True if successful
        """
        # Check if .lib files already exist
        lib_single = os.path.join(fftw_path, 'libfftw3f-3.lib')
        lib_double = os.path.join(fftw_path, 'libfftw3-3.lib')
        
        if os.path.exists(lib_single) and os.path.exists(lib_double):
            if progress_callback:
                progress_callback("FFTW .lib files already exist")
            return True
        
        # Find lib.exe from MSVC installation
        # vcvars64.bat is in: ...\VC\Auxiliary\Build\vcvars64.bat
        # lib.exe is in: ...\VC\Tools\MSVC\{version}\bin\Hostx64\x64\lib.exe
        
        vcvars_dir = os.path.dirname(msvc_vcvars_path)
        vc_dir = os.path.dirname(os.path.dirname(vcvars_dir))  # Go up to VC directory
        tools_dir = os.path.join(vc_dir, 'Tools', 'MSVC')
        
        # Find MSVC version subdirectory
        lib_exe = None
        if os.path.exists(tools_dir):
            for version_dir in os.listdir(tools_dir):
                potential_lib = os.path.join(
                    tools_dir,
                    version_dir,
                    'bin',
                    'Hostx64',
                    'x64',
                    'lib.exe'
                )
                if os.path.exists(potential_lib):
                    lib_exe = potential_lib
                    break
        
        if not lib_exe:
            raise Exception("Could not find lib.exe in MSVC installation")
        
        # Generate single precision .lib
        def_single = os.path.join(fftw_path, 'libfftw3f-3.def')
        if os.path.exists(def_single) and not os.path.exists(lib_single):
            if progress_callback:
                progress_callback("Generating libfftw3f-3.lib (single precision)...")
            
            cmd = [
                lib_exe,
                f'/def:{def_single}',
                f'/out:{lib_single}',
                '/machine:x64'
            ]
            
            result = subprocess.run(
                cmd,
                cwd=fftw_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                raise Exception(f"Failed to generate single precision .lib: {result.stderr}")
        
        # Generate double precision .lib
        def_double = os.path.join(fftw_path, 'libfftw3-3.def')
        if os.path.exists(def_double) and not os.path.exists(lib_double):
            if progress_callback:
                progress_callback("Generating libfftw3-3.lib (double precision)...")
            
            cmd = [
                lib_exe,
                f'/def:{def_double}',
                f'/out:{lib_double}',
                '/machine:x64'
            ]
            
            result = subprocess.run(
                cmd,
                cwd=fftw_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                raise Exception(f"Failed to generate double precision .lib: {result.stderr}")
        
        if progress_callback:
            progress_callback("FFTW .lib files generated successfully")
        
        return True
    
    def _download_file(
        self,
        url: str,
        destination: str,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        max_retries: int = 3
    ) -> None:
        """
        Download a file with progress tracking, retry logic, and resume capability
        
        Args:
            url: Download URL
            destination: Destination file path
            progress_callback: Optional callback(bytes_downloaded, total_bytes)
            max_retries: Maximum number of retry attempts
        """
        import time
        
        for attempt in range(max_retries):
            try:
                # Check if partial download exists
                downloaded_size = 0
                if os.path.exists(destination):
                    downloaded_size = os.path.getsize(destination)
                
                # Set up headers for resume
                headers = {}
                if downloaded_size > 0:
                    headers['Range'] = f'bytes={downloaded_size}-'
                
                # Make request
                response = requests.get(
                    url,
                    headers=headers,
                    stream=True,
                    timeout=60  # Increased timeout for large files
                )
                
                # Check if server supports resume
                if downloaded_size > 0 and response.status_code not in [200, 206]:
                    # Server doesn't support range requests, start from beginning
                    downloaded_size = 0
                    response = requests.get(url, stream=True, timeout=60)
                
                response.raise_for_status()
                
                # Get total size
                if 'content-length' in response.headers:
                    total_size = int(response.headers['content-length'])
                    if response.status_code == 206:  # Partial content
                        # Add already downloaded size
                        total_size += downloaded_size
                else:
                    total_size = 0
                
                # Open file in append mode if resuming, write mode otherwise
                mode = 'ab' if (downloaded_size > 0 and response.status_code == 206) else 'wb'
                
                with open(destination, mode) as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded_size += len(chunk)
                            
                            if progress_callback:
                                progress_callback(downloaded_size, total_size)
                
                # Download successful
                return
                
            except (requests.exceptions.ChunkedEncodingError,
                    requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout,
                    Exception) as e:
                
                if attempt < max_retries - 1:
                    # Exponential backoff: wait 2^attempt seconds
                    wait_time = 2 ** attempt
                    print(f"Download failed (attempt {attempt + 1}/{max_retries}): {str(e)}")
                    print(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                else:
                    # Final attempt failed
                    raise Exception(f"Download failed after {max_retries} attempts: {str(e)}")
