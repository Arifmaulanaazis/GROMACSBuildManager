# GROMACS Build Manager

<div align="center">

![GROMACS Build Manager](gromacs_builder_icon.png)

**Professional GUI Application for Building GROMACS on Windows**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![PySide6](https://img.shields.io/badge/PySide6-6.0+-green.svg)](https://pypi.org/project/PySide6/)

</div>

## Overview

GROMACS Build Manager is a professional graphical user interface application designed to streamline the compilation and configuration of [GROMACS](https://www.gromacs.org/) (GROningen MAchine for Chemical Simulations) molecular dynamics software on Windows platforms. This tool addresses the complexity of building GROMACS from source by providing automated detection of build dependencies, intelligent configuration management, and real-time build monitoring.

## Key Features

### 🔍 Automated Build Environment Detection
- Automatically detects **Microsoft Visual C++ (MSVC)** compilers (2015-2022)
- Detects **NVIDIA CUDA Toolkit** for GPU-accelerated builds
- Locates **CMake** and **Ninja** build systems
- Smart disable of CUDA builds when toolkit is not available

### ⚙️ Multi-Configuration Build Support
- Build multiple GROMACS versions simultaneously
- Configure different optimization flags (CUDA/CPU, various SIMD architectures)
- Parallel build queue management with real-time progress tracking
- Support for **AVX2_256**, **AVX_256**, **SSE4.1**, and **SSE2** SIMD optimizations

### 📦 FFTW Integration
- **FFTW 3.3.5**: Auto-download prebuilt binaries with automatic `.lib` generation
- **FFTW 3.3.10**: Automated build from source with customizable options:
  - Double and single precision support
  - SSE2, AVX, AVX2 SIMD optimizations
  - Threading (OpenMP) configuration
  - Custom installation directory

### 🔄 Intelligent Download Management
- Retry logic with exponential backoff (3 attempts: 1s, 2s, 4s delays)
- HTTP Range request support for resumable downloads
- Progress bars with real-time size tracking (MB display)
- Handles network interruptions gracefully

### 📊 Real-time Build Monitoring
- Live CMake and Ninja output streaming
- Comprehensive logging with color-coded levels:
  - 🔵 **INFO**: General information
  - 🟠 **WARNING**: Warnings and potential issues
  - 🔴 **ERROR**: Build errors
  - 🟢 **SUCCESS**: Successful operations
  - ⚫ **DEBUG**: Debug information
- Timestamp for each log entry `[YYYY-MM-DD HH:MM:SS]`
- Save logs to file for analysis

## Screenshots

> *Coming soon*

## Installation

### Prerequisites

- **Python 3.8 or higher**
- **Microsoft Visual Studio** with C++ development tools (2015-2022)
- **CMake** 3.5 or higher
- **Git** (optional, for cloning)

### Quick Start

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Arifmaulanaazis/GromacsBuildManager.git
   cd GromacsBuildManager
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application:**
   ```bash
   python gromacs_builder_gui.py
   ```

## Usage

### Basic Workflow

1. **Launch the application** - The GUI will automatically detect installed build tools
2. **Configure paths** - Verify or manually set paths for MSVC, CUDA, CMake, Ninja, and FFTW
3. **Add GROMACS sources** - Download or point to existing GROMACS source directories
4. **Configure build options:**
   - Select build modes (CPU, CUDA)
   - Choose SIMD optimizations
   - Set installation directory
5. **Start build** - Monitor progress in real-time with live logs
6. **Build completion** - Find binaries in configured installation directory

### FFTW Setup

#### Option 1: FFTW 3.3.5 (Recommended for quick setup)
1. Click "Download" button in FFTW section
2. Choose "Yes" to download FFTW 3.3.5
3. Application automatically generates required `.lib` files

#### Option 2: FFTW 3.3.10 (For customization)
1. Click "Download" button in FFTW section
2. Choose "No" to skip 3.3.5
3. Choose "Yes" to build 3.3.10 from source
4. Configure build options in the dialog
5. Application downloads source and compiles automatically

## Technical Implementation

### Architecture
- **Framework**: PySide6 (Qt for Python)
- **Threading**: QThread for background task execution
- **Build System**: CMake + Ninja
- **Compiler**: Microsoft Visual C++ (cl.exe)

### Key Components
- **PathDetector**: Automated detection of build tools and dependencies
- **DependencyManager**: Download and setup of required dependencies
- **BuildWorker**: Multi-threaded build execution with real-time output
- **FFTWBuilder**: Automated FFTW compilation from source
- **DownloadWorker**: Background download with progress tracking and retry logic

## Requirements

```
PySide6>=6.0.0
requests>=2.25.0
beautifulsoup4>=4.12.2
```

## System Requirements

- **OS**: Windows 10/11 (64-bit)
- **RAM**: 8 GB minimum, 16 GB recommended
- **Disk Space**: 10 GB minimum for build artifacts
- **Internet**: Required for downloading dependencies

## References

1. Abraham, M. J., et al. (2015). GROMACS: High performance molecular simulations through multi-level parallelism from laptops to supercomputers. *SoftwareX*, 1-2, 19-25. https://doi.org/10.1016/j.softx.2015.06.001

2. Frigo, M., & Johnson, S. G. (2005). The design and implementation of FFTW3. *Proceedings of the IEEE*, 93(2), 216-231. https://doi.org/10.1109/JPROC.2004.840301

3. Qt Group. (2024). Qt for Python (PySide6). https://www.qt.io/qt-for-python

## Citation

If you use GROMACS Build Manager in your research, please cite:

```
Azis, A. M. (2026). GROMACS Build Manager: A Professional GUI Application 
for Building GROMACS on Windows (Version 1.0.0) [Computer software]. 
https://github.com/Arifmaulanaazis/GromacsBuildManager
```

**BibTeX:**
```bibtex
@software{azis2026gromacs,
  author = {Azis, Arif Maulana},
  title = {GROMACS Build Manager},
  year = {2026},
  version = {1.0.0},
  url = {https://github.com/Arifmaulanaazis/GromacsBuildManager}
}
```

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- **GROMACS Development Team** for the excellent molecular dynamics software
- **FFTW Developers** for the Fast Fourier Transform library
- **Qt Group** for PySide6 framework
- **Kitware** for CMake build system
- **Ninja Build** contributors

## Author

**Arif Maulana Azis**

## Support

For issues, questions, or suggestions, please [open an issue](https://github.com/Arifmaulanaazis/GromacsBuildManager/issues) on GitHub.

---

<div align="center">
Made with ❤️ for the Computational Chemistry Community
</div>
