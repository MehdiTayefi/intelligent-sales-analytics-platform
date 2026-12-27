class ApplicationError(Exception):
    code = "application_error"
    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidFilename(ApplicationError):
    code = "invalid_filename"


class UnsupportedFileType(ApplicationError):
    code = "unsupported_file_type"
    status_code = 415


class InvalidFileContent(ApplicationError):
    code = "invalid_file_content"
    status_code = 422


class EmptyFile(ApplicationError):
    code = "empty_file"
    status_code = 422


class FileTooLarge(ApplicationError):
    code = "file_too_large"
    status_code = 413


class DatasetNotFound(ApplicationError):
    code = "dataset_not_found"
    status_code = 404


class StorageError(ApplicationError):
    code = "storage_error"
    status_code = 500
