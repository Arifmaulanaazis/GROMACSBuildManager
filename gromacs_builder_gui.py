"""
GROMACS Build Manager GUI
Professional PySide6 application for building GROMACS on Windows
"""

import sys
import os
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QPushButton, QTextEdit, QProgressBar,
    QGroupBox, QLineEdit, QSpinBox, QCheckBox, QFileDialog,
    QTableWidget, QTableWidgetItem, QMessageBox, QComboBox,
    QGridLayout, QHeaderView, QScrollArea, QProgressDialog
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QTextCursor

from models.build_config import BuildConfig, SourceConfig
from workers.build_worker import BuildWorker
from workers.download_worker import DownloadWorker
from utils.path_detector import PathDetector
from utils.dependency_manager import DependencyManager
from utils.logger import Logger
import resources_rc  # Import embedded resources


class MainWindow(QMainWindow):
    """Main application window"""
    
    def __init__(self):
        super().__init__()
        
        # Initialize logger
        self.logger = Logger.get_instance()
        
        # Initialize configuration
        self.config = BuildConfig()
        self.build_worker = None
        
        # Initialize managers
        self.path_detector = PathDetector()
        self.dependency_manager = DependencyManager()
        
        # Setup UI
        self.init_ui()
        
        # Auto-detect paths on startup
        QTimer.singleShot(500, self.auto_detect_paths)
    
    def init_ui(self):
        """Initialize user interface"""
        self.setWindowTitle("GROMACS Build Manager")
        self.setGeometry(100, 100, 1200, 800)
        
        # Set application icon from embedded resources
        from PySide6.QtGui import QIcon, QPixmap
        self.setWindowIcon(QIcon(":/icons/gromacs_builder_icon.png"))
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout(central_widget)
        
        # Tab widget
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)
        
        # Create tabs
        self.config_tab = self.create_config_tab()
        self.build_tab = self.create_build_tab()
        self.logs_tab = self.create_logs_tab()
        self.about_tab = self.create_about_tab()
        
        self.tabs.addTab(self.config_tab, "Configuration")
        self.tabs.addTab(self.build_tab, "Build")
        self.tabs.addTab(self.logs_tab, "Logs")
        self.tabs.addTab(self.about_tab, "About")
    
    def create_config_tab(self) -> QWidget:
        """Create configuration tab"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Create scroll area for configuration
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        
        # Source paths section
        source_group = QGroupBox("Source Paths")
        source_layout = QVBoxLayout(source_group)
        
        # Source table
        self.source_table = QTableWidget(0, 5)
        self.source_table.setHorizontalHeaderLabels(['Path', 'Version', 'Install Path', 'Enabled', 'Actions'])
        self.source_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)  # Path
        self.source_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Version
        self.source_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)  # Install Path (editable)
        self.source_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Enabled
        self.source_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Actions
        self.source_table.setMaximumHeight(200)
        source_layout.addWidget(self.source_table)
        
        # Add source button
        add_source_layout = QHBoxLayout()
        self.add_source_btn = QPushButton("Add Source Path")
        self.add_source_btn.clicked.connect(self.add_source_path)
        add_source_layout.addWidget(self.add_source_btn)
        
        self.download_source_btn = QPushButton("Download GROMACS Source")
        self.download_source_btn.clicked.connect(self.download_gromacs_source)
        add_source_layout.addWidget(self.download_source_btn)
        add_source_layout.addStretch()
        
        source_layout.addLayout(add_source_layout)
        scroll_layout.addWidget(source_group)
        
        # Build options section
        build_opts_group = QGroupBox("Build Options")
        build_opts_layout = QVBoxLayout(build_opts_group)
        
        # Build modes
        modes_layout = QHBoxLayout()
        self.cuda_check = QCheckBox("CUDA (GPU)")
        self.cpu_check = QCheckBox("CPU Only")
        self.cpu_check.setChecked(True)
        modes_layout.addWidget(self.cuda_check)
        modes_layout.addWidget(self.cpu_check)
        
        # MPI support
        self.mpi_check = QCheckBox("MPI (Message Passing Interface)")
        modes_layout.addWidget(self.mpi_check)
        
        modes_layout.addStretch()
        build_opts_layout.addLayout(modes_layout)
        
        # SIMD options
        simd_label = QLabel("SIMD Architectures:")
        simd_label.setStyleSheet("font-weight: bold; margin-top: 10px;")
        build_opts_layout.addWidget(simd_label)
        
        simd_grid = QGridLayout()
        simd_options = BuildConfig.VALID_SIMD_OPTIONS
        self.simd_checks = {}
        
        for idx, simd in enumerate(simd_options):
            checkbox = QCheckBox(simd)
            if simd == 'AUTO':
                checkbox.setChecked(True)
            self.simd_checks[simd] = checkbox
            row = idx // 4
            col = idx % 4
            simd_grid.addWidget(checkbox, row, col)
        
        build_opts_layout.addLayout(simd_grid)
        scroll_layout.addWidget(build_opts_group)
        
        # Advanced settings section
        advanced_group = QGroupBox("Advanced Settings")
        advanced_layout = QGridLayout(advanced_group)
        
        # CPU threads
        advanced_layout.addWidget(QLabel("CPU Threads:"), 0, 0)
        self.cpu_threads_spin = QSpinBox()
        self.cpu_threads_spin.setMinimum(1)
        self.cpu_threads_spin.setMaximum(128)
        cpu_count = self.path_detector.get_cpu_count()
        self.cpu_threads_spin.setValue(max(1, cpu_count - 2))
        advanced_layout.addWidget(self.cpu_threads_spin, 0, 1)
        advanced_layout.addWidget(QLabel(f"(Auto-detected: {cpu_count})"), 0, 2)
        
        # CUDA architectures
        advanced_layout.addWidget(QLabel("CUDA Architectures:"), 1, 0)
        self.cuda_arch_edit = QLineEdit("75;80;86;89;90;100;120;121")
        advanced_layout.addWidget(self.cuda_arch_edit, 1, 1, 1, 2)
        
        # Install directory
        advanced_layout.addWidget(QLabel("Install Base Directory:"), 2, 0)
        self.install_dir_edit = QLineEdit("C:\\")
        advanced_layout.addWidget(self.install_dir_edit, 2, 1)
        install_browse_btn = QPushButton("Browse")
        install_browse_btn.clicked.connect(self.browse_install_dir)
        advanced_layout.addWidget(install_browse_btn, 2, 2)
        
        # Precision selection
        from PySide6.QtWidgets import QRadioButton, QButtonGroup
        advanced_layout.addWidget(QLabel("Precision:"), 3, 0)
        precision_widget = QWidget()
        precision_layout = QHBoxLayout(precision_widget)
        precision_layout.setContentsMargins(0, 0, 0, 0)
        
        self.precision_group = QButtonGroup()
        self.precision_single = QRadioButton("Single")
        self.precision_double = QRadioButton("Double")
        self.precision_both = QRadioButton("Both")
        self.precision_single.setChecked(True)  # Default to single precision
        
        self.precision_group.addButton(self.precision_single, 0)
        self.precision_group.addButton(self.precision_double, 1)
        self.precision_group.addButton(self.precision_both, 2)
        
        precision_layout.addWidget(self.precision_single)
        precision_layout.addWidget(self.precision_double)
        precision_layout.addWidget(self.precision_both)
        precision_layout.addStretch()
        
        advanced_layout.addWidget(precision_widget, 3, 1, 1, 2)
        
        scroll_layout.addWidget(advanced_group)
        
        # Paths section
        paths_group = QGroupBox("Tool Paths")
        paths_layout = QGridLayout(paths_group)
        
        # MSVC
        paths_layout.addWidget(QLabel("MSVC:"), 0, 0)
        self.msvc_combo = QComboBox()
        paths_layout.addWidget(self.msvc_combo, 0, 1)
        msvc_browse_btn = QPushButton("Browse")
        msvc_browse_btn.clicked.connect(lambda: self.browse_file(self.msvc_combo, "Select vcvars64.bat", "Batch files (*.bat)"))
        paths_layout.addWidget(msvc_browse_btn, 0, 2)
        
        # CUDA
        paths_layout.addWidget(QLabel("CUDA Toolkit:"), 1, 0)
        self.cuda_edit = QLineEdit()
        paths_layout.addWidget(self.cuda_edit, 1, 1)
        cuda_browse_btn = QPushButton("Browse")
        cuda_browse_btn.clicked.connect(lambda: self.browse_directory(self.cuda_edit, "Select CUDA Toolkit Directory"))
        paths_layout.addWidget(cuda_browse_btn, 1, 2)
        
        # CMake
        paths_layout.addWidget(QLabel("CMake:"), 2, 0)
        self.cmake_edit = QLineEdit("cmake")
        paths_layout.addWidget(self.cmake_edit, 2, 1)
        cmake_browse_btn = QPushButton("Browse")
        cmake_browse_btn.clicked.connect(lambda: self.browse_file(self.cmake_edit, "Select cmake.exe", "Executables (*.exe)"))
        paths_layout.addWidget(cmake_browse_btn, 2, 2)
        
        # Ninja
        paths_layout.addWidget(QLabel("Ninja:"), 3, 0)
        self.ninja_edit = QLineEdit()
        paths_layout.addWidget(self.ninja_edit, 3, 1)
        ninja_browse_btn = QPushButton("Browse")
        ninja_browse_btn.clicked.connect(lambda: self.browse_file(self.ninja_edit, "Select ninja.exe", "Executables (*.exe)"))
        paths_layout.addWidget(ninja_browse_btn, 3, 2)
        
        # FFTW
        paths_layout.addWidget(QLabel("FFTW:"), 4, 0)
        self.fftw_edit = QLineEdit()
        paths_layout.addWidget(self.fftw_edit, 4, 1)
        fftw_layout = QHBoxLayout()
        fftw_browse_btn = QPushButton("Browse")
        fftw_browse_btn.clicked.connect(lambda: self.browse_directory(self.fftw_edit, "Select FFTW Directory"))
        fftw_layout.addWidget(fftw_browse_btn)
        fftw_download_btn = QPushButton("Download")
        fftw_download_btn.clicked.connect(self.download_fftw)
        fftw_layout.addWidget(fftw_download_btn)
        fftw_widget = QWidget()
        fftw_widget.setLayout(fftw_layout)
        paths_layout.addWidget(fftw_widget, 4, 2)
        
        scroll_layout.addWidget(paths_group)
        scroll_layout.addStretch()
        
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)
        
        # Action buttons
        action_layout = QHBoxLayout()
        action_layout.addStretch()
        
        self.validate_btn = QPushButton("Validate Configuration")
        self.validate_btn.clicked.connect(self.validate_configuration)
        action_layout.addWidget(self.validate_btn)
        
        self.start_build_btn = QPushButton("Start Build")
        self.start_build_btn.clicked.connect(self.start_build)
        self.start_build_btn.setStyleSheet("font-weight: bold; padding: 8px 20px;")
        action_layout.addWidget(self.start_build_btn)
        
        layout.addLayout(action_layout)
        
        return widget
    
    def create_build_tab(self) -> QWidget:
        """Create build progress tab"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Overall progress
        progress_group = QGroupBox("Build Progress")
        progress_layout = QVBoxLayout(progress_group)
        
        self.overall_progress = QProgressBar()
        self.overall_progress.setTextVisible(True)
        self.overall_progress.setFormat("%v / %m builds (%p%)")
        progress_layout.addWidget(self.overall_progress)
        
        # Current build info
        info_layout = QGridLayout()
        info_layout.addWidget(QLabel("Current Build:"), 0, 0)
        self.current_build_label = QLabel("Not started")
        self.current_build_label.setStyleSheet("font-weight: bold;")
        info_layout.addWidget(self.current_build_label, 0, 1)
        
        info_layout.addWidget(QLabel("Status:"), 1, 0)
        self.build_status_label = QLabel("Idle")
        info_layout.addWidget(self.build_status_label, 1, 1)
        
        progress_layout.addLayout(info_layout)
        layout.addWidget(progress_group)
        
        # Build queue
        queue_group = QGroupBox("Build Queue")
        queue_layout = QVBoxLayout(queue_group)
        self.queue_text = QTextEdit()
        self.queue_text.setReadOnly(True)
        self.queue_text.setMaximumHeight(200)
        queue_layout.addWidget(self.queue_text)
        layout.addWidget(queue_group)
        
        layout.addStretch()
        
        # Control buttons
        control_layout = QHBoxLayout()
        control_layout.addStretch()
        
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.clicked.connect(self.toggle_pause)
        self.pause_btn.setEnabled(False)
        control_layout.addWidget(self.pause_btn)
        
        self.stop_btn = QPushButton("Stop All")
        self.stop_btn.clicked.connect(self.stop_build)
        self.stop_btn.setEnabled(False)
        control_layout.addWidget(self.stop_btn)
        
        layout.addLayout(control_layout)
        
        return widget
    
    def create_logs_tab(self) -> QWidget:
        """Create logs tab"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Toolbar
        toolbar_layout = QHBoxLayout()
        
        self.auto_scroll_check = QCheckBox("Auto-scroll")
        self.auto_scroll_check.setChecked(True)
        toolbar_layout.addWidget(self.auto_scroll_check)
        
        toolbar_layout.addStretch()
        
        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.clear_logs)
        toolbar_layout.addWidget(clear_btn)
        
        save_btn = QPushButton("Save to File...")
        save_btn.clicked.connect(self.save_logs)
        toolbar_layout.addWidget(save_btn)
        
        layout.addLayout(toolbar_layout)
        
        # Log viewer
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Consolas", 9))
        layout.addWidget(self.log_text)
        
        return widget
    
    def create_about_tab(self) -> QWidget:
        """Create professional about tab"""
        widget = QWidget()
        main_layout = QVBoxLayout(widget)
        
        # Create scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll_content = QWidget()
        content_layout = QVBoxLayout(scroll_content)
        content_layout.setContentsMargins(40, 20, 40, 20)
        content_layout.setSpacing(20)
        
        # Header Section
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setSpacing(20)
        
        # App Icon
        from PySide6.QtGui import QPixmap
        icon_label = QLabel()
        pixmap = QPixmap(":/icons/gromacs_builder_icon.png")
        icon_label.setPixmap(pixmap.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        header_layout.addWidget(icon_label)
        
        # Title and Version
        title_widget = QWidget()
        title_layout = QVBoxLayout(title_widget)
        title_layout.setSpacing(5)
        
        name_label = QLabel("GROMACS Build Manager")
        name_font = QFont()
        name_font.setPointSize(20)
        name_font.setBold(True)
        name_label.setFont(name_font)
        title_layout.addWidget(name_label)
        
        version_label = QLabel("Version 1.0.0 (2026)")
        version_font = QFont()
        version_font.setPointSize(10)
        version_label.setFont(version_font)
        version_label.setStyleSheet("color: #7f8c8d;")
        title_layout.addWidget(version_label)
        
        title_layout.addStretch()
        header_layout.addWidget(title_widget)
        header_layout.addStretch()
        
        content_layout.addWidget(header_widget)
        
        # Separator
        separator = QLabel()
        separator.setStyleSheet("background-color: #bdc3c7; min-height: 2px; max-height: 2px;")
        content_layout.addWidget(separator)
        
        # Overview Section
        overview_group = QGroupBox("Overview")
        overview_layout = QVBoxLayout()
        
        overview_text = QLabel(
            "GROMACS Build Manager is a professional graphical user interface application "
            "designed to streamline the compilation and configuration of GROMACS "
            "(GROningen MAchine for Chemical Simulations) molecular dynamics software "
            "on Windows platforms. This tool addresses the complexity of building "
            "GROMACS from source by providing automated detection of build dependencies, "
            "intelligent configuration management, and real-time build monitoring."
        )
        overview_text.setWordWrap(True)
        overview_text.setTextFormat(Qt.PlainText)
        overview_text.setAlignment(Qt.AlignJustify)
        overview_layout.addWidget(overview_text)
        
        overview_group.setLayout(overview_layout)
        content_layout.addWidget(overview_group)
        
        # Key Features
        features_group = QGroupBox("Key Features")
        features_layout = QVBoxLayout()
        
        features_text = QLabel(
            "• Automated Build Environment Detection: Automatically detects Microsoft Visual C++ (MSVC), "
            "NVIDIA CUDA Toolkit, CMake, and Ninja build systems\n\n"
            "• Multi-Configuration Build Support: Enables simultaneous compilation of multiple GROMACS "
            "versions with different optimization flags (CUDA/CPU, various SIMD architectures)\n\n"
            "• FFTW Integration: Supports both FFTW 3.3.5 (prebuilt binaries) and FFTW 3.3.10 "
            "(automated source compilation with customizable precision and SIMD options)\n\n"
            "• Intelligent Download Management: Implements retry logic with exponential backoff "
            "and HTTP range request support for resumable downloads\n\n"
            "• Real-time Build Monitoring: Provides live CMake and Ninja output with comprehensive "
            "logging (INFO, WARNING, ERROR, SUCCESS, DEBUG levels) and progress tracking"
        )
        features_text.setWordWrap(True)
        features_text.setTextFormat(Qt.PlainText)
        features_text.setAlignment(Qt.AlignJustify)
        features_layout.addWidget(features_text)
        
        features_group.setLayout(features_layout)
        content_layout.addWidget(features_group)
        
        # Technical Stack
        tech_group = QGroupBox("Technical Implementation")
        tech_layout = QVBoxLayout()
        
        tech_text = QLabel(
            "Built with PySide6 (Qt for Python), this application employs a multi-threaded "
            "architecture using QThread for background task execution, ensuring responsive UI "
            "during long-running compilation processes. The application interfaces with industry-standard "
            "build tools including CMake (cross-platform build system generator), Ninja "
            "(small build system with focus on speed), and Microsoft Visual C++ compiler toolchain."
        )
        tech_text.setWordWrap(True)
        tech_text.setTextFormat(Qt.PlainText)
        tech_text.setAlignment(Qt.AlignJustify)
        tech_layout.addWidget(tech_text)
        
        tech_group.setLayout(tech_layout)
        content_layout.addWidget(tech_group)
        
        # References Section
        refs_group = QGroupBox("References & Dependencies")
        refs_layout = QVBoxLayout()
        
        refs_text = QLabel(
            "1. Abraham, M. J., et al. (2015). GROMACS: High performance molecular simulations "
            "through multi-level parallelism from laptops to supercomputers. "
            "SoftwareX, 1-2, 19-25. https://doi.org/10.1016/j.softx.2015.06.001\n\n"
            "2. Frigo, M., & Johnson, S. G. (2005). The design and implementation of FFTW3. "
            "Proceedings of the IEEE, 93(2), 216-231. https://doi.org/10.1109/JPROC.2004.840301\n\n"
            "3. Qt Group. (2024). Qt for Python (PySide6). https://www.qt.io/qt-for-python\n\n"
            "4. Kitware, Inc. (2024). CMake - Cross Platform Make. https://cmake.org\n\n"
            "5. Martin, E. (2024). Ninja Build System. https://ninja-build.org"
        )
        refs_text.setWordWrap(True)
        refs_text.setTextFormat(Qt.PlainText)
        refs_text.setAlignment(Qt.AlignJustify)
        refs_text.setStyleSheet("font-size: 9pt;")
        refs_layout.addWidget(refs_text)
        
        refs_group.setLayout(refs_layout)
        content_layout.addWidget(refs_group)
        
        # Repository and Author
        info_widget = QWidget()
        info_layout = QHBoxLayout(info_widget)
        info_layout.setSpacing(20)
        
        # Repository
        repo_group = QGroupBox("Repository")
        repo_layout = QVBoxLayout()
        repo_link = QLabel(
            '<a href="https://github.com/Arifmaulanaazis/GromacsBuildManager">'
            'github.com/Arifmaulanaazis/GromacsBuildManager</a>'
        )
        repo_link.setOpenExternalLinks(True)
        repo_link.setAlignment(Qt.AlignCenter)
        repo_layout.addWidget(repo_link)
        repo_group.setLayout(repo_layout)
        info_layout.addWidget(repo_group)
        
        # Author
        author_group = QGroupBox("Author")
        author_layout = QVBoxLayout()
        author_label = QLabel("Arif Maulana Azis")
        author_label.setAlignment(Qt.AlignCenter)
        author_label.setStyleSheet("font-weight: bold;")
        author_layout.addWidget(author_label)
        author_group.setLayout(author_layout)
        info_layout.addWidget(author_group)
        
        # License
        license_group = QGroupBox("License")
        license_layout = QVBoxLayout()
        license_label = QLabel("MIT License")
        license_label.setAlignment(Qt.AlignCenter)
        license_link = QLabel('<a href="https://opensource.org/licenses/MIT">Open Source Initiative</a>')
        license_link.setOpenExternalLinks(True)
        license_link.setAlignment(Qt.AlignCenter)
        license_layout.addWidget(license_label)
        license_layout.addWidget(license_link)
        license_group.setLayout(license_layout)
        info_layout.addWidget(license_group)
        
        content_layout.addWidget(info_widget)
        
        # Citation
        citation_group = QGroupBox("How to Cite")
        citation_layout = QVBoxLayout()
        
        citation_label = QLabel("If you use this software in your research, please cite:")
        citation_label.setStyleSheet("font-style: italic; margin-bottom: 10px;")
        citation_layout.addWidget(citation_label)
        
        citation_text = QTextEdit()
        citation_text.setReadOnly(True)
        citation_text.setMaximumHeight(120)
        citation_text.setPlainText(
            "Azis, A. M. (2026). GROMACS Build Manager: A Professional GUI Application "
            "for Building GROMACS on Windows (Version 1.0.0) [Computer software]. "
            "https://github.com/Arifmaulanaazis/GromacsBuildManager\n\n"
            "@software{azis2026gromacs,\n"
            "  author = {Azis, Arif Maulana},\n"
            "  title = {GROMACS Build Manager},\n"
            "  year = {2026},\n"
            "  version = {1.0.0},\n"
            "  url = {https://github.com/Arifmaulanaazis/GromacsBuildManager}\n"
            "}"
        )
        citation_text.setStyleSheet("font-family: 'Courier New', monospace; font-size: 9pt;")
        citation_layout.addWidget(citation_text)
        
        copy_citation_btn = QPushButton("📋 Copy Citation")
        copy_citation_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(citation_text.toPlainText())
        )
        citation_layout.addWidget(copy_citation_btn)
        
        citation_group.setLayout(citation_layout)
        content_layout.addWidget(citation_group)
        
        content_layout.addStretch()
        
        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll)
        
        return widget
    
    def auto_detect_paths(self):
        layout = QVBoxLayout(widget)
        layout.setAlignment(Qt.AlignCenter)
        
        # Create scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setAlignment(Qt.AlignCenter)
        
        # App Icon
        from PySide6.QtGui import QPixmap
        icon_label = QLabel()
        pixmap = QPixmap(":/icons/gromacs_builder_icon.png")
        icon_label.setPixmap(pixmap.scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        icon_label.setAlignment(Qt.AlignCenter)
        scroll_layout.addWidget(icon_label)
        
        # App Name
        name_label = QLabel("GROMACS Build Manager")
        name_font = QFont()
        name_font.setPointSize(24)
        name_font.setBold(True)
        name_label.setFont(name_font)
        name_label.setAlignment(Qt.AlignCenter)
        scroll_layout.addWidget(name_label)
        
        # Version
        version_label = QLabel("Version 1.0.0")
        version_font = QFont()
        version_font.setPointSize(12)
        version_label.setFont(version_font)
        version_label.setAlignment(Qt.AlignCenter)
        version_label.setStyleSheet("color: #7f8c8d;")
        scroll_layout.addWidget(version_label)
        
        scroll_layout.addSpacing(20)
        
        # Description
        desc_label = QLabel(
            "Professional PySide6 application for building GROMACS on Windows.\n\n"
            "This application provides an intuitive graphical interface for compiling "
            "GROMACS molecular dynamics software with advanced features including:\n"
            "• Automatic detection of build tools (MSVC, CUDA, CMake, Ninja)\n"
            "• Multi-source and multi-configuration builds\n"
            "• FFTW 3.3.5 prebuilt and 3.3.10 automated build from source\n"
            "• Real-time build logging with progress tracking\n"
            "• Download retry and resume capabilities\n"
            "• Customizable SIMD optimizations"
        )
        desc_label.setWordWrap(True)
        desc_label.setAlignment(Qt.AlignCenter)
        desc_label.setMaximumWidth(600)
        scroll_layout.addWidget(desc_label)
        
        scroll_layout.addSpacing(20)
        
        # GitHub Repository
        github_group = QGroupBox("Repository")
        github_layout = QVBoxLayout()
        
        github_link = QLabel(
            '<a href="https://github.com/Arifmaulanaazis/GromacsBuildManager">'
            'github.com/Arifmaulanaazis/GromacsBuildManager</a>'
        )
        github_link.setOpenExternalLinks(True)
        github_link.setAlignment(Qt.AlignCenter)
        github_layout.addWidget(github_link)
        
        github_group.setLayout(github_layout)
        scroll_layout.addWidget(github_group)
        
        # Author Information
        author_group = QGroupBox("Author")
        author_layout = QVBoxLayout()
        
        author_label = QLabel("Arif Maulana Azis")
        author_label.setAlignment(Qt.AlignCenter)
        author_label.setStyleSheet("font-weight: bold;")
        author_layout.addWidget(author_label)
        
        author_group.setLayout(author_layout)
        scroll_layout.addWidget(author_group)
        
        # Citation
        citation_group = QGroupBox("Citation")
        citation_layout = QVBoxLayout()
        
        citation_text = QTextEdit()
        citation_text.setReadOnly(True)
        citation_text.setMaximumHeight(150)
        citation_text.setPlainText(
            "If you use GROMACS Build Manager in your research, please cite:\n\n"
            "Azis, A. M. (2026). GROMACS Build Manager: A Professional GUI Application "
            "for Building GROMACS on Windows. GitHub repository. "
            "https://github.com/Arifmaulanaazis/GromacsBuildManager\n\n"
            "BibTeX:\n"
            "@software{azis2026gromacs,\n"
            "  author = {Azis, Arif Maulana},\n"
            "  title = {GROMACS Build Manager},\n"
            "  year = {2026},\n"
            "  url = {https://github.com/Arifmaulanaazis/GromacsBuildManager}\n"
            "}"
        )
        citation_layout.addWidget(citation_text)
        
        copy_citation_btn = QPushButton("Copy Citation")
        copy_citation_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(citation_text.toPlainText())
        )
        citation_layout.addWidget(copy_citation_btn)
        
        citation_group.setLayout(citation_layout)
        scroll_layout.addWidget(citation_group)
        
        # License
        license_group = QGroupBox("License")
        license_layout = QVBoxLayout()
        
        license_label = QLabel("MIT License - Free and Open Source")
        license_label.setAlignment(Qt.AlignCenter)
        license_layout.addWidget(license_label)
        
        license_group.setLayout(license_layout)
        scroll_layout.addWidget(license_group)
        
        # Credits
        credits_group = QGroupBox("Powered By")
        credits_layout = QVBoxLayout()
        
        credits_text = QLabel(
            "• PySide6 - Qt for Python\n"
            "• GROMACS - Molecular Dynamics Software\n"
            "• CMake - Build System Generator\n"
            "• Ninja - Build System\n"
            "• FFTW - Fast Fourier Transform Library"
        )
        credits_text.setAlignment(Qt.AlignCenter)
        credits_layout.addWidget(credits_text)
        
        credits_group.setLayout(credits_layout)
        scroll_layout.addWidget(credits_group)
        
        scroll_layout.addStretch()
        
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)
        
        return widget
    
    def auto_detect_paths(self):
        """Auto-detect tool paths"""
        self.log("Auto-detecting tool paths...")
        
        # Detect MSVC
        msvc_paths = self.path_detector.detect_msvc_paths()
        if msvc_paths:
            for msvc in msvc_paths:
                display = f"{msvc['version']} {msvc['edition']}"
                self.msvc_combo.addItem(display, msvc['path'])
            self.log(f"Found {len(msvc_paths)} MSVC installation(s)")
        else:
            self.log("WARNING: No MSVC installation found")
        
        # Detect CUDA
        cuda_info = self.path_detector.detect_cuda_toolkit()
        if cuda_info:
            self.cuda_edit.setText(cuda_info['path'])
            self.cuda_check.setEnabled(True)
            self.log(f"Found CUDA {cuda_info['version']}")
        else:
            self.cuda_check.setEnabled(False)
            self.cuda_check.setChecked(False)
            self.cuda_check.setToolTip("CUDA Toolkit not detected on this system")
            self.log("CUDA Toolkit not found - CUDA builds disabled", "WARNING")
        
        # Detect CMake
        cmake_info = self.path_detector.detect_cmake()
        if cmake_info:
            self.cmake_edit.setText(cmake_info['path'])
            self.log(f"Found CMake {cmake_info['version']}")
        else:
            self.log("CMake not found", "WARNING")
        
        # Detect Ninja
        ninja_path = self.path_detector.detect_ninja()
        if ninja_path:
            self.ninja_edit.setText(ninja_path)
            self.log(f"Found Ninja: {ninja_path}")
        else:
            self.log("Ninja not found - will attempt auto-download", "WARNING")
            self.download_ninja()
        
        # Detect FFTW
        fftw_info = self.path_detector.detect_fftw()
        if fftw_info:
            self.fftw_edit.setText(fftw_info['path'])
            fftw_type = fftw_info['type']
            fftw_version = fftw_info['version']
            
            if not fftw_info['has_lib']:
                if fftw_type == 'prebuilt':
                    self.log(f"Found FFTW {fftw_version} (prebuilt) - generating .lib files...")
                    self.generate_fftw_libs()
                else:
                    self.log(f"Found FFTW {fftw_version} (built from source) but .lib files missing")
            else:
                self.log(f"Found FFTW {fftw_version} ({fftw_type})")
        else:
            self.log("FFTW not found", "WARNING")
        
        # Detect MS-MPI
        msmpi_info = self.path_detector.detect_msmpi()
        if msmpi_info:
            self.log(f"Found Microsoft MPI {msmpi_info['version']}")
            self.mpi_check.setToolTip(f"Microsoft MPI {msmpi_info['version']} detected at {msmpi_info['path']}")
        else:
            self.log("Microsoft MPI not found", "WARNING")
            self.mpi_check.setEnabled(False)
            self.mpi_check.setToolTip("Microsoft MPI not detected - Click to download and install")
            # Add click handler for download
            self.mpi_check.clicked.connect(self.download_msmpi)
    
    def download_msmpi(self):
        """Download and suggest install for Microsoft MPI"""
        response = QMessageBox.question(
            self,
            "Microsoft MPI Required",
            "Microsoft MPI is required for MPI builds but was not detected.\n\n"
            "Would you like to download Microsoft MPI installer?\n\n"
            "After downloading, you'll need to run the installer manually,\n"
            "then restart this application to detect MPI.",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if response != QMessageBox.Yes:
            return
        
        try:
            import requests
            from bs4 import BeautifulSoup
            
            # Scrape Microsoft Learn page for latest MS-MPI download link
            url = "https://learn.microsoft.com/en-us/message-passing-interface/microsoft-mpi"
            self.log("Fetching Microsoft MPI download link from Microsoft Learn...")
            
            headers = {'User-Agent': 'Mozilla/5.0'}
            page = requests.get(url, headers=headers, timeout=10)
            soup = BeautifulSoup(page.content, 'html.parser')
            
            # Find download links (look for msmpisetup.exe)
            download_link = None
            for link in soup.find_all('a', href=True):
                href = link['href']
                if 'download.microsoft.com' in href and 'msmpisetup' in href.lower():
                    download_link = href
                    break
            
            if not download_link:
                # Fallback to direct search pattern
                self.log("Searching for download link pattern...", "WARNING")
                for link in soup.find_all('a', href=True):
                    if 'download' in link['href'].lower() and 'mpi' in link['href'].lower():
                        download_link = link['href']
                        break
            
            if not download_link:
                QMessageBox.critical(
                    self,
                    "Download Link Not Found",
                    "Could not find Microsoft MPI download link automatically.\n\n"
                    "Please visit:\n"
                    "https://learn.microsoft.com/en-us/message-passing-interface/microsoft-mpi\n\n"
                    "and download MS-MPI manually."
                )
                return
            
            # Download MS-MPI installer
            self.log(f"Found download link: {download_link}")
            import os
            download_path = os.path.join(os.path.expanduser("~"), "Downloads", "msmpisetup.exe")
            
            # Create progress dialog
            progress_dialog = QProgressDialog("Downloading Microsoft MPI...", "Cancel", 0, 100, self)
            progress_dialog.setWindowModality(Qt.WindowModal)
            progress_dialog.setWindowTitle("Downloading MS-MPI")
            
            # Download
            self.log(f"Downloading to: {download_path}")
            with requests.get(download_link, stream=True, headers=headers) as r:
                r.raise_for_status()
                total_size = int(r.headers.get('content-length', 0))
                downloaded = 0
                
                with open(download_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        if progress_dialog.wasCanceled():
                            self.log("Download cancelled", "WARNING")
                            return
                        
                        f.write(chunk)
                        downloaded += len(chunk)
                        progress = int((downloaded / total_size) * 100) if total_size > 0 else 0
                        progress_dialog.setValue(progress)
            
            progress_dialog.close()
            
            QMessageBox.information(
                self,
                "Download Complete",
                f"Microsoft MPI installer downloaded to:\n{download_path}\n\n"
                "Please run the installer to install MS-MPI,\n"
                "then restart this application."
            )
            self.log(f"Microsoft MPI downloaded successfully: {download_path}", "SUCCESS")
            
        except ImportError:
            QMessageBox.critical(
                self,
                "Missing Dependencies",
                "beautifulsoup4 package is required for web scraping.\n\n"
                "Please install it using:\npip install beautifulsoup4"
            )
        except Exception as e:
            self.log(f"Failed to download MS-MPI: {str(e)}", "ERROR")
            QMessageBox.critical(
                self,
                "Download Failed",
                f"Failed to download Microsoft MPI:\n{str(e)}\n\n"
                "Please download manually from:\n"
                "https://learn.microsoft.com/en-us/message-passing-interface/microsoft-mpi"
            )
    
    def download_ninja(self):
        # Create progress dialog
        progress_dialog = QProgressDialog("Downloading Ninja...", "Cancel", 0, 100, self)
        progress_dialog.setWindowTitle("Download Progress")
        progress_dialog.setWindowModality(Qt.WindowModal)
        progress_dialog.setMinimumDuration(0)
        
        # Create download worker
        self.download_worker = DownloadWorker(self.dependency_manager, 'ninja')
        
        # Connect signals
        self.download_worker.progress_update.connect(
            lambda cur, total: self._update_download_progress(progress_dialog, cur, total)
        )
        self.download_worker.status_message.connect(lambda msg: progress_dialog.setLabelText(msg))
        self.download_worker.download_complete.connect(
            lambda path: self._on_ninja_downloaded(path, progress_dialog)
        )
        self.download_worker.download_error.connect(
            lambda error: self._on_download_error(error, progress_dialog, "Ninja")
        )
        progress_dialog.canceled.connect(self.download_worker.stop)
        
        # Start download
        self.download_worker.start()
        progress_dialog.exec()
    
    def download_fftw(self):
        """Download FFTW library"""
        # First offer FFTW 3.3.5 (prebuilt)
        reply = QMessageBox.question(
            self,
            "Download FFTW",
            "FFTW 3.3.5 (prebuilt with DLL) is recommended.\n\n"
            "Do you want to download FFTW 3.3.5?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            # Download FFTW 3.3.5 with progress dialog
            progress_dialog = QProgressDialog("Downloading FFTW 3.3.5...", "Cancel", 0, 100, self)
            progress_dialog.setWindowTitle("Download Progress")
            progress_dialog.setWindowModality(Qt.WindowModal)
            progress_dialog.setMinimumDuration(0)
            
            # Create download worker
            self.download_worker = DownloadWorker(
                self.dependency_manager,
                'fftw',
                version='3.3.5',
                architecture='64'
            )
            
            # Connect signals
            self.download_worker.progress_update.connect(
                lambda cur, total: self._update_download_progress(progress_dialog, cur, total)
            )
            self.download_worker.status_message.connect(lambda msg: progress_dialog.setLabelText(msg))
            self.download_worker.download_complete.connect(
                lambda path: self._on_fftw_downloaded(path, progress_dialog)
            )
            self.download_worker.download_error.connect(
                lambda error: self._on_download_error(error, progress_dialog, "FFTW 3.3.5")
            )
            progress_dialog.canceled.connect(self.download_worker.stop)
            
            # Start download
            self.download_worker.start()
            progress_dialog.exec()
        else:
            # Offer FFTW 3.3.10 automated build
            reply_source = QMessageBox.question(
                self,
                "Build FFTW 3.3.10 from Source",
                "FFTW 3.3.10 requires building from source.\n\n"
                "This application can automatically:\n"
                "• Download FFTW 3.3.10 source code\n"
                "• Build with customizable options\n"
                "• Install to a directory of your choice\n\n"
                "Do you want to build FFTW 3.3.10 now?",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply_source == QMessageBox.Yes:
                self.show_fftw_build_dialog()
    
    def show_fftw_build_dialog(self):
        """Show dialog for FFTW build configuration"""
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QGroupBox, QProgressBar
        from PySide6.QtCore import Qt
        
        dialog = QDialog(self)
        dialog.setWindowTitle("Build FFTW 3.3.10 Configuration")
        dialog.setModal(True)
        dialog.resize(500, 400)
        
        layout = QVBoxLayout(dialog)
        form_layout = QFormLayout()
        
        # Install directory
        install_layout = QHBoxLayout()
        install_edit = QLineEdit("C:\\fftw-3.3.10-install")
        install_layout.addWidget(install_edit)
        install_browse = QPushButton("Browse")
        install_browse.clicked.connect(
            lambda: self.browse_directory(install_edit, "Select FFTW Install Directory")
        )
        install_layout.addWidget(install_browse)
        install_widget = QWidget()
        install_widget.setLayout(install_layout)
        form_layout.addRow("Install Directory:", install_widget)
        
        # Precision options
        double_check = QCheckBox("Build Double Precision")
        double_check.setChecked(True)
        form_layout.addRow("", double_check)
        
        single_check = QCheckBox("Build Single Precision")
        single_check.setChecked(True)
        form_layout.addRow("", single_check)
        
        # SIMD Optimizations
        simd_group = QGroupBox("SIMD Optimizations")
        simd_layout = QVBoxLayout()
        sse2_check = QCheckBox("Enable SSE2")
        sse2_check.setChecked(True)
        simd_layout.addWidget(sse2_check)
        
        avx_check = QCheckBox("Enable AVX")
        avx_check.setChecked(True)
        simd_layout.addWidget(avx_check)
        
        avx2_check = QCheckBox("Enable AVX2")
        avx2_check.setChecked(True)
        simd_layout.addWidget(avx2_check)
        
        threads_check = QCheckBox("Enable Threading (OpenMP)")
        threads_check.setChecked(False)
        simd_layout.addWidget(threads_check)
        
        simd_group.setLayout(simd_layout)
        layout.addLayout(form_layout)
        layout.addWidget(simd_group)
        
        # Buttons
        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)
        
        if dialog.exec() == QDialog.Accepted:
            # Start FFTW build
            self.start_fftw_build({
                'install_dir': install_edit.text(),
                'build_double': double_check.isChecked(),
                'build_single': single_check.isChecked(),
                'build_both_precision': double_check.isChecked() and single_check.isChecked(),
                'enable_sse2': sse2_check.isChecked(),
                'enable_avx': avx_check.isChecked(),
                'enable_avx2': avx2_check.isChecked(),
                'enable_threads': threads_check.isChecked()
            })
    
    def start_fftw_build(self, build_config):
        """Start FFTW build process"""
        # First download source with progress
        version = "3.3.10"
        
        progress_dialog = QProgressDialog(
            f"Downloading FFTW {version} source...", "Cancel", 0, 100, self
        )
        progress_dialog.setWindowTitle("Download Progress")
        progress_dialog.setWindowModality(Qt.WindowModal)
        progress_dialog.setMinimumDuration(0)
        
        # Create download worker
        self.download_worker = DownloadWorker(
            self.dependency_manager,
            'fftw_source',
            version=version
        )
        
        # Connect signals
        self.download_worker.progress_update.connect(
            lambda cur, total: self._update_download_progress(progress_dialog, cur, total)
        )
        self.download_worker.status_message.connect(lambda msg: progress_dialog.setLabelText(msg))
        self.download_worker.download_complete.connect(
            lambda path: self._start_fftw_build_worker(path, build_config, progress_dialog)
        )
        self.download_worker.download_error.connect(
            lambda error: self._on_download_error(error, progress_dialog, f"FFTW {version} source")
        )
        progress_dialog.canceled.connect(self.download_worker.stop)
        
        # Start download
        self.download_worker.start()
        progress_dialog.exec()
    
    def _start_fftw_build_worker(self, source_path, build_config, download_dialog):
        """Start FFTW build worker after download completes"""
        import os
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton, QMessageBox, QProgressBar
        from PySide6.QtGui import QFont
        from PySide6.QtCore import Qt
        
        download_dialog.close()
        self.log(f"FFTW source downloaded: {source_path}")
        
        # Import FFTWBuilder
        from workers.fftw_builder import FFTWBuilder
        
        # Create build dialog
        build_dialog = QDialog(self)
        build_dialog.setWindowTitle("Building FFTW 3.3.10")
        build_dialog.setModal(True)
        build_dialog.resize(700, 500)
        
        layout = QVBoxLayout(build_dialog)
        
        # Progress bar
        progress_bar = QProgressBar()
        progress_bar.setMaximum(2 if build_config['build_both_precision'] else 1)
        layout.addWidget(progress_bar)
        
        # Log viewer
        log_text = QTextEdit()
        log_text.setReadOnly(True)
        log_text.setFont(QFont("Consolas", 9))
        layout.addWidget(log_text)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(build_dialog.reject)
        close_btn.setEnabled(False)
        button_layout.addWidget(close_btn)
        layout.addLayout(button_layout)
        
        # Prepare build config
        full_config = {
            **build_config,
            'source_dir': source_path,
            'build_dir': os.path.join(os.path.dirname(source_path), 'fftw-build'),
            'msvc_path': self.msvc_combo.currentData()
        }
        
        # Create and start builder
        fftw_builder = FFTWBuilder(full_config)
        fftw_builder.log_message.connect(lambda msg: log_text.append(msg))
        fftw_builder.progress_update.connect(lambda cur, total: progress_bar.setValue(cur))
        fftw_builder.build_complete.connect(
            lambda path: self._on_fftw_build_complete(path, build_dialog, close_btn)
        )
        fftw_builder.build_error.connect(
            lambda error: self._on_fftw_build_error(error, build_dialog, close_btn)
        )
        
        fftw_builder.start()
        
        # Show dialog
        build_dialog.exec()
    
    def _on_fftw_build_complete(self, install_path, dialog, close_btn):
        """Handle FFTW build completion"""
        close_btn.setEnabled(True)
        self.fftw_edit.setText(install_path)
        self.log(f"FFTW built successfully: {install_path}", "SUCCESS")
        QMessageBox.information(
            self,
            "Build Complete",
            f"FFTW 3.3.10 built successfully!\n\nInstalled to: {install_path}"
        )
    
    def _on_fftw_build_error(self, error, dialog, close_btn):
        """Handle FFTW build error"""
        close_btn.setEnabled(True)
        self.log(f"FFTW build failed: {error}", "ERROR")
        QMessageBox.critical(
            self,
            "Build Error",
            f"FFTW build failed:\n{error}"
        )
    
    def generate_fftw_libs(self):
        """Generate FFTW .lib files"""
        fftw_path = self.fftw_edit.text()
        msvc_path = self.msvc_combo.currentData()
        
        if not fftw_path or not msvc_path:
            return
        
        try:
            self.log("Generating FFTW .lib files...")
            self.dependency_manager.generate_fftw_lib(
                fftw_path,
                msvc_path,
                progress_callback=lambda msg: self.log(msg)
            )
            self.log("FFTW .lib files generated successfully")
        except Exception as e:
            self.log(f"ERROR generating FFTW .lib files: {str(e)}")
    
    def download_gromacs_source(self):
        """Download GROMACS source code"""
        # Ask for version
        from PySide6.QtWidgets import QInputDialog
        version, ok = QInputDialog.getText(
            self,
            "Download GROMACS",
            "Enter GROMACS version (e.g., 2025.1):"
        )
        
        if not ok or not version:
            return
        
        # Ask for destination
        dest_dir = QFileDialog.getExistingDirectory(
            self,
            "Select Destination Directory"
        )
        
        if not dest_dir:
            return
        
        # Create progress dialog
        progress_dialog = QProgressDialog(
            f"Downloading GROMACS {version}...", "Cancel", 0, 100, self
        )
        progress_dialog.setWindowTitle("Download Progress")
        progress_dialog.setWindowModality(Qt.WindowModal)
        progress_dialog.setMinimumDuration(0)
        
        # Create download worker
        self.download_worker = DownloadWorker(
            self.dependency_manager,
            'gromacs',
            version=version,
            destination=dest_dir
        )
        
        # Connect signals
        self.download_worker.progress_update.connect(
            lambda cur, total: self._update_download_progress(progress_dialog, cur, total)
        )
        self.download_worker.status_message.connect(lambda msg: progress_dialog.setLabelText(msg))
        self.download_worker.download_complete.connect(
            lambda path: self._on_gromacs_downloaded(path, version, progress_dialog)
        )
        self.download_worker.download_error.connect(
            lambda error: self._on_download_error(error, progress_dialog, f"GROMACS {version}")
        )
        progress_dialog.canceled.connect(self.download_worker.stop)
        
        # Start download
        self.download_worker.start()
        progress_dialog.exec()
    
    def add_source_path(self):
        """Add source path manually"""
        from PySide6.QtWidgets import QInputDialog
        
        # Browse for directory
        source_dir = QFileDialog.getExistingDirectory(
            self,
            "Select GROMACS Source Directory"
        )
        
        if not source_dir:
            return
        
        # Ask for version
        version, ok = QInputDialog.getText(
            self,
            "GROMACS Version",
            "Enter GROMACS version (e.g., 2025.1):"
        )
        
        if not ok or not version:
            return
        
        self.add_source_to_table(source_dir, version)
    
    def add_source_to_table(self, path: str, version: str):
        """Add source to table"""
        row = self.source_table.rowCount()
        self.source_table.insertRow(row)
        
        # Path
        path_item = QTableWidgetItem(path)
        self.source_table.setItem(row, 0, path_item)
        
        # Version
        version_item = QTableWidgetItem(version)
        self.source_table.setItem(row, 1, version_item)
        
        # Install Path (editable)
        install_base = self.install_dir_edit.text() or "C:\\"
        default_install = os.path.join(install_base, f"gmx_{version}_{{mode}}_{{simd}}")
        install_edit = QLineEdit(default_install)
        install_edit.setPlaceholderText("Auto-generated from base directory")
        self.source_table.setCellWidget(row, 2, install_edit)
        
        # Enabled checkbox
        enabled_check = QCheckBox()
        enabled_check.setChecked(True)
        enabled_widget = QWidget()
        enabled_layout = QHBoxLayout(enabled_widget)
        enabled_layout.addWidget(enabled_check)
        enabled_layout.setAlignment(Qt.AlignCenter)
        enabled_layout.setContentsMargins(0, 0, 0, 0)
        self.source_table.setCellWidget(row, 3, enabled_widget)
        
        # Remove button
        remove_btn = QPushButton("Remove")
        remove_btn.clicked.connect(lambda: self.remove_source(row))
        self.source_table.setCellWidget(row, 4, remove_btn)
    
    def remove_source(self, row: int):
        """Remove source from table"""
        self.source_table.removeRow(row)
    
    def validate_configuration(self):
        """Validate build configuration"""
        errors = self.build_config_from_ui().validate()
        
        if errors:
            QMessageBox.warning(
                self,
                "Configuration Errors",
                "Configuration validation failed:\n\n" + "\n".join(f"- {e}" for e in errors)
            )
        else:
            QMessageBox.information(
                self,
                "Configuration Valid",
                "Configuration is valid and ready to build!"
            )
    
    def build_config_from_ui(self) -> BuildConfig:
        """Build configuration from UI"""
        config = BuildConfig()
        
        # Sources
        for row in range(self.source_table.rowCount()):
            path = self.source_table.item(row, 0).text()
            version = self.source_table.item(row, 1).text()
            enabled_widget = self.source_table.cellWidget(row, 3)
            enabled = enabled_widget.findChild(QCheckBox).isChecked()
            
            config.sources.append(SourceConfig(path, version, enabled))
        
        # Build modes
        config.build_modes = []
        if self.cuda_check.isChecked():
            config.build_modes.append('CUDA')
        if self.cpu_check.isChecked():
            config.build_modes.append('CPU')
        
        # SIMD options
        config.simd_options = [
            simd for simd, checkbox in self.simd_checks.items()
            if checkbox.isChecked()
        ]
        
        # Advanced settings
        config.cpu_threads = self.cpu_threads_spin.value()
        config.cuda_architectures = self.cuda_arch_edit.text()
        config.install_base_dir = self.install_dir_edit.text()
        
        # Paths
        config.msvc_path = self.msvc_combo.currentData() or ""
        config.cuda_path = self.cuda_edit.text()
        config.cmake_path = self.cmake_edit.text()
        config.ninja_path = self.ninja_edit.text()
        config.fftw_path = self.fftw_edit.text()
        
        # Precision
        if self.precision_single.isChecked():
            config.precision = 'single'
        elif self.precision_double.isChecked():
            config.precision = 'double'
        else:
            config.precision = 'both'
        
        # MPI
        config.enable_mpi = self.mpi_check.isChecked()
        
        return config
    
    def start_build(self):
        """Start build process"""
        # Build configuration from UI
        self.config = self.build_config_from_ui()
        
        # Validate
        errors = self.config.validate()
        if errors:
            QMessageBox.critical(
                self,
                "Configuration Errors",
                "Cannot start build:\n\n" + "\n".join(f"- {e}" for e in errors)
            )
            return
        
        # Show build combinations
        combinations = self.config.get_build_combinations()
        self.log(f"\nStarting build with {len(combinations)} configuration(s):")
        self.queue_text.clear()
        for source, mode, simd in combinations:
            desc = f"{source.version} - {mode} - {simd}"
            self.log(f"  - {desc}")
            self.queue_text.append(f"⏳ {desc}")
        
        # Setup progress
        self.overall_progress.setMaximum(len(combinations))
        self.overall_progress.setValue(0)
        
        # Switch to build tab
        self.tabs.setCurrentIndex(1)
        
        # Create and start worker
        self.build_worker = BuildWorker(self.config)
        self.build_worker.log_message.connect(self.log)
        self.build_worker.progress_update.connect(self.update_progress)
        self.build_worker.build_started.connect(self.on_build_started)
        self.build_worker.build_completed.connect(self.on_build_completed)
        self.build_worker.all_builds_completed.connect(self.on_all_builds_completed)
        self.build_worker.error_occurred.connect(self.on_error)
        
        self.build_worker.start()
        
        # Update UI
        self.start_build_btn.setEnabled(False)
        self.pause_btn.setEnabled(True)
        self.stop_btn.setEnabled(True)
        self.build_status_label.setText("Running")
    
    def toggle_pause(self):
        """Toggle pause/resume"""
        if self.build_worker:
            if self.build_worker.is_paused:
                self.build_worker.resume()
                self.pause_btn.setText("Pause")
                self.build_status_label.setText("Running")
            else:
                self.build_worker.pause()
                self.pause_btn.setText("Resume")
                self.build_status_label.setText("Paused")
    
    def stop_build(self):
        """Stop build process"""
        if self.build_worker:
            reply = QMessageBox.question(
                self,
                "Stop Build",
                "Are you sure you want to stop all builds?",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                self.build_worker.stop()
                self.log("\nBuild process stopped by user")
                self.build_status_label.setText("Stopped")
    
    def update_progress(self, current: int, total: int):
        """Update progress bar"""
        self.overall_progress.setValue(current)
    
    def on_build_started(self, description: str):
        """Handle build started"""
        self.current_build_label.setText(description)
    
    def on_build_completed(self, description: str, success: bool):
        """Handle build completed"""
        status = "✓" if success else "✗"
        # Update queue display would go here
    
    def on_all_builds_completed(self, all_successful: bool):
        """Handle all builds completed"""
        self.start_build_btn.setEnabled(True)
        self.pause_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.build_status_label.setText("Completed")
        self.current_build_label.setText("All builds completed")
        
        if all_successful:
            self.log("All builds completed successfully!", "SUCCESS")
            QMessageBox.information(
                self,
                "Build Complete",
                "All builds completed successfully!"
            )
        else:
            QMessageBox.warning(
                self,
                "Build Complete",
                "Some builds failed. Check logs for details."
            )
    
    def on_error(self, error_msg: str):
        """Handle build error"""
        self.log(error_msg, "ERROR")
    
    def log(self, message: str, level: str = "INFO"):
        """
        Add log message with timestamp and level
        
        Args:
            message: Log message
            level: Log level (INFO, WARNING, ERROR, DEBUG, SUCCESS)
        """
        from datetime import datetime
        
        # Add timestamp to message
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        formatted_message = f"[{timestamp}] [{level}] {message}"
        
        # Color coding based on level
        color_map = {
            "INFO": "#3498db",      # Blue
            "WARNING": "#f39c12",   # Orange
            "ERROR": "#e74c3c",     # Red
            "DEBUG": "#95a5a6",     # Gray
            "SUCCESS": "#2ecc71"    # Green
        }
        
        color = color_map.get(level, "#ecf0f1")  # Default white
        
        # Append with HTML color formatting
        html_message = f'<span style="color: {color};">{formatted_message}</span>'
        self.log_text.append(html_message)
        
        # Auto-scroll
        if self.auto_scroll_check.isChecked():
            cursor = self.log_text.textCursor()
            cursor.movePosition(QTextCursor.End)
            self.log_text.setTextCursor(cursor)
        
        # Also log to file (plain text)
        if level == "ERROR":
            self.logger.error(message)
        elif level == "WARNING":
            self.logger.warning(message)
        elif level == "DEBUG":
            self.logger.debug(message)
        else:
            self.logger.info(message)
    
    def clear_logs(self):
        """Clear log display"""
        self.log_text.clear()
    
    def save_logs(self):
        """Save logs to file"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Logs",
            "gromacs_build_log.txt",
            "Text Files (*.txt);;All Files (*)"
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(self.log_text.toPlainText())
                QMessageBox.information(self, "Success", "Logs saved successfully")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save logs:\n{str(e)}")
    
    def browse_directory(self, line_edit: QLineEdit, title: str):
        """Browse for directory"""
        directory = QFileDialog.getExistingDirectory(self, title)
        if directory:
            line_edit.setText(directory)
    
    def browse_file(self, widget, title: str, file_filter: str):
        """Browse for file"""
        file_path, _ = QFileDialog.getOpenFileName(self, title, "", file_filter)
        if file_path:
            if isinstance(widget, QLineEdit):
                widget.setText(file_path)
            elif isinstance(widget, QComboBox):
                widget.addItem(file_path, file_path)
                widget.setCurrentIndex(widget.count() - 1)
    
    def browse_install_dir(self):
        """Browse for install directory"""
        directory = QFileDialog.getExistingDirectory(
            self,
            "Select Installation Base Directory"
        )
        if directory:
            self.install_dir_edit.setText(directory)
    
    # Download helper methods
    def _update_download_progress(self, dialog: QProgressDialog, current: int, total: int):
        """Update download progress dialog"""
        if total > 0:
            percent = int((current / total) * 100)
            dialog.setValue(percent)
            # Update label with size info
            current_mb = current / (1024 * 1024)
            total_mb = total / (1024 * 1024)
            dialog.setLabelText(f"Downloading: {current_mb:.1f} MB / {total_mb:.1f} MB")
    
    def _on_ninja_downloaded(self, ninja_path: str, dialog: QProgressDialog):
        """Handle Ninja download completion"""
        dialog.close()
        self.ninja_edit.setText(ninja_path)
        self.log(f"Ninja downloaded successfully: {ninja_path}")
        QMessageBox.information(self, "Success", f"Ninja downloaded successfully to:\n{ninja_path}")
    
    def _on_gromacs_downloaded(self, gromacs_path: str, version: str, dialog: QProgressDialog):
        """Handle GROMACS download completion"""
        dialog.close()
        self.log(f"GROMACS {version} downloaded: {gromacs_path}")
        self.add_source_to_table(gromacs_path, version)
        QMessageBox.information(
            self,
            "Success",
            f"GROMACS {version} downloaded successfully to:\n{gromacs_path}"
        )
    
    def _on_fftw_downloaded(self, fftw_path: str, dialog: QProgressDialog):
        """Handle FFTW download completion"""
        dialog.close()
        self.fftw_edit.setText(fftw_path)
        self.log(f"FFTW downloaded: {fftw_path}")
        # Generate .lib files
        self.generate_fftw_libs()
        QMessageBox.information(self, "Success", f"FFTW downloaded successfully to:\n{fftw_path}")
    
    def _on_download_error(self, error_msg: str, dialog: QProgressDialog, item_name: str):
        """Handle download error"""
        dialog.close()
        self.log(f"ERROR downloading {item_name}: {error_msg}")
        QMessageBox.critical(self, "Download Error", f"Failed to download {item_name}:\n{error_msg}")


def main():
    """Main entry point"""
    app = QApplication(sys.argv)
    
    # Set application style
    app.setStyle("Fusion")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
