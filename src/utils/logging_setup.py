import logging


def setup_logging(log_file: str, level: str, console: bool = True):
    log_level_number = getattr(logging, level.upper(), logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")

    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(log_level_number)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    # Keep console output concise and visible by default; file receives configured level.
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level_number)
    
    # Avoid adding duplicate file handlers when called multiple times
    # Check if a FileHandler with the same baseFilename already exists
    file_handler_exists = False
    for handler in root_logger.handlers:
        if isinstance(handler, logging.FileHandler) and getattr(handler, 'baseFilename', None) == getattr(file_handler, 'baseFilename', None):
            file_handler_exists = True
            break
            
    if not file_handler_exists:
        root_logger.addHandler(file_handler)

    # Ensure console logging is enabled when requested. If an existing
    # StreamHandler is present (possibly added by another library), update
    # its level/formatter so console output matches our configured level.
    if console:
        existing_console_handler = None
        for handler in root_logger.handlers:
            # FileHandler is a subclass of StreamHandler, so we must explicitly exclude it
            # to find the actual console handler (stderr/stdout).
            if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler):
                existing_console_handler = handler
                break
        
        if existing_console_handler:
            existing_console_handler.setLevel(log_level_number)
            existing_console_handler.setFormatter(formatter)
        else:
            console_handler.setLevel(log_level_number)
            root_logger.addHandler(console_handler)
