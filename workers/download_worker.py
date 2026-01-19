"""Download worker for background downloads with progress tracking"""

from PySide6.QtCore import QThread, Signal


class DownloadWorker(QThread):
    """Worker thread for downloading files in background"""
    
    # Signals
    progress_update = Signal(int, int)  # current bytes, total bytes
    status_message = Signal(str)
    download_complete = Signal(str)  # result path
    download_error = Signal(str)  # error message
    
    def __init__(self, dependency_manager, download_type, **kwargs):
        super().__init__()
        self.dependency_manager = dependency_manager
        self.download_type = download_type
        self.kwargs = kwargs
        self.should_stop = False
    
    def run(self):
        """Execute download"""
        try:
            if self.download_type == 'ninja':
                self.status_message.emit("Downloading Ninja...")
                result = self.dependency_manager.download_ninja(
                    progress_callback=self._progress_callback
                )
                
            elif self.download_type == 'gromacs':
                version = self.kwargs.get('version')
                destination = self.kwargs.get('destination')
                self.status_message.emit(f"Downloading GROMACS {version}...")
                result = self.dependency_manager.download_gromacs(
                    version,
                    destination,
                    progress_callback=self._progress_callback
                )
                
            elif self.download_type == 'fftw':
                version = self.kwargs.get('version', '3.3.5')
                architecture = self.kwargs.get('architecture', '64')
                self.status_message.emit(f"Downloading FFTW {version}...")
                result = self.dependency_manager.download_fftw(
                    version,
                    architecture,
                    progress_callback=self._progress_callback
                )
            
            elif self.download_type == 'fftw_source':
                version = self.kwargs.get('version', '3.3.10')
                self.status_message.emit(f"Downloading FFTW {version} source...")
                result = self.dependency_manager.download_fftw_source(
                    version,
                    progress_callback=self._progress_callback
                )
            else:
                raise ValueError(f"Unknown download type: {self.download_type}")
            
            if not self.should_stop:
                self.download_complete.emit(result)
                
        except Exception as e:
            self.download_error.emit(str(e))
    
    def _progress_callback(self, current, total):
        """Progress callback that emits signal"""
        if not self.should_stop:
            self.progress_update.emit(current, total)
    
    def stop(self):
        """Stop the download"""
        self.should_stop = True
