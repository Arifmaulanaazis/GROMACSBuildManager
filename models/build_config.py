"""Data models for build configuration"""

from dataclasses import dataclass, field
from typing import List


@dataclass
class SourceConfig:
    """Configuration for a GROMACS source code path"""
    path: str
    version: str
    enabled: bool = True
    custom_install_dir: str = ""  # Custom installation directory (optional)


@dataclass
class BuildConfig:
    """Complete build configuration"""
    
    # Source configurations
    sources: List[SourceConfig] = field(default_factory=list)
    
    # Build options
    build_modes: List[str] = field(default_factory=lambda: ['CPU'])  # 'CUDA', 'CPU'
    simd_options: List[str] = field(default_factory=lambda: ['AUTO'])
    precision: str = 'single'  # 'single', 'double', or 'both'
    enable_mpi: bool = False  # Enable MPI support
    
    # CUDA settings
    cuda_architectures: str = '75;80;86;89;90;100;120;121'
    
    # Performance settings
    cpu_threads: int = 1
    
    # Tool paths
    fftw_path: str = ''
    msvc_path: str = ''
    cuda_path: str = ''
    cmake_path: str = 'cmake'
    ninja_path: str = 'ninja'
    
    # Installation settings
    install_base_dir: str = 'C:\\'
    
    # Valid options for validation
    VALID_BUILD_MODES = ['CUDA', 'CPU']
    VALID_SIMD_OPTIONS = [
        'AUTO',
        'None',
        'SSE2',
        'SSE4.1',
        'AVX_128_FMA',
        'AVX_256',
        'AVX2_256',
        'AVX2_128',
        'AVX_512',
        'AVX_512_KNL',
        'ARM_NEON_ASIMD',
        'ARM_SVE',
        'IBM_VSX',
        'Reference'
    ]
    
    def validate(self) -> List[str]:
        """
        Validate build configuration
        
        Returns:
            List of error messages (empty if valid)
        """
        errors = []
        
        # Validate sources
        if not self.sources:
            errors.append("No source paths configured")
        
        for source in self.sources:
            if not source.path:
                errors.append(f"Source path missing for version {source.version}")
            if not source.version:
                errors.append(f"Version missing for source {source.path}")
        
        # Validate build modes
        if not self.build_modes:
            errors.append("No build modes selected")
        
        for mode in self.build_modes:
            if mode not in self.VALID_BUILD_MODES:
                errors.append(f"Invalid build mode: {mode}")
        
        # Validate SIMD options
        if not self.simd_options:
            errors.append("No SIMD options selected")
        
        for simd in self.simd_options:
            if simd not in self.VALID_SIMD_OPTIONS:
                errors.append(f"Invalid SIMD option: {simd}")
        
        # Validate required paths
        if not self.msvc_path:
            errors.append("MSVC path not configured")
        
        if 'CUDA' in self.build_modes and not self.cuda_path:
            errors.append("CUDA path required for CUDA builds")
        
        if not self.fftw_path:
            errors.append("FFTW path not configured")
        
        # Validate CPU threads
        if self.cpu_threads < 1:
            errors.append("CPU threads must be at least 1")
        
        return errors
    
    def get_build_combinations(self) -> List[tuple]:
        """
        Generate all build combinations
        
        Returns:
            List of tuples: (source_config, build_mode, simd_option)
        """
        combinations = []
        
        for source in self.sources:
            if not source.enabled:
                continue
            
            for mode in self.build_modes:
                for simd in self.simd_options:
                    combinations.append((source, mode, simd))
        
        return combinations
