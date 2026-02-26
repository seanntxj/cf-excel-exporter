import csv
import os
import secrets
import time
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, field_validator

app = FastAPI(title="CSV Export API")

EXPORTS_DIR = Path("exports")
EXPORTS_DIR.mkdir(exist_ok=True)

FILE_EXPIRY_SECONDS = 60


class ExportRequest(BaseModel):
    filename: str
    data: list[dict]

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Filename cannot be empty")
        # Remove .csv extension if provided, we'll add it ourselves
        if v.lower().endswith(".csv"):
            v = v[:-4]
        # Sanitize filename to prevent path traversal and header issues
        v = v.replace('"', "").replace("/", "_").replace("\\", "_").replace("..", "_")
        return v

    @field_validator("data")
    @classmethod
    def validate_data(cls, v: list[dict]) -> list[dict]:
        if not v:
            raise ValueError("Data must be a non-empty list")
        if not all(isinstance(item, dict) for item in v):
            raise ValueError("All items in data must be objects")
        if not all(item.keys() for item in v):
            raise ValueError("Data objects cannot be empty")
        return v


class ExportResponse(BaseModel):
    success: bool
    download_url: str
    filename: str
    expires_in_seconds: int


def delete_file(filepath: Path) -> None:
    """Delete a file if it exists."""
    try:
        if filepath.exists():
            filepath.unlink()
    except OSError:
        pass


def cleanup_expired_files() -> None:
    """Delete files older than FILE_EXPIRY_SECONDS from exports directory."""
    try:
        now = time.time()
        for filepath in EXPORTS_DIR.iterdir():
            if filepath.is_file():
                file_age = now - filepath.stat().st_mtime
                if file_age > FILE_EXPIRY_SECONDS:
                    filepath.unlink()
    except OSError:
        pass


@app.post("/export-csv", response_model=ExportResponse)
async def export_csv(
    request: Request,
    body: ExportRequest,
    background_tasks: BackgroundTasks,
) -> ExportResponse:
    """
    Export structured data to a CSV file.

    Accepts a JSON object with:
    - filename: Name for the CSV file (without extension)
    - data: List of objects to export (all objects should have consistent keys)

    Returns an absolute download URL for the generated CSV file.
    The file expires after 60 seconds.
    """
    # Clean up expired files in background
    background_tasks.add_task(cleanup_expired_files)

    # Generate unique filename
    unique_suffix = secrets.token_hex(4)
    filename = f"{body.filename}_{unique_suffix}.csv"
    filepath = EXPORTS_DIR / filename

    # Get all unique keys from first row as CSV headers
    headers = list(body.data[0].keys())

    try:
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            writer.writerows(body.data)
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Failed to write CSV file: {e}")

    # Construct absolute download URL
    base_url = str(request.base_url).rstrip("/")
    download_url = f"{base_url}/download/{filename}"

    return ExportResponse(
        success=True,
        download_url=download_url,
        filename=filename,
        expires_in_seconds=FILE_EXPIRY_SECONDS,
    )


@app.get("/download/{filename}")
async def download_file(
    filename: str,
    background_tasks: BackgroundTasks,
) -> FileResponse:
    """
    Download a generated CSV file.

    The file is automatically deleted after the download completes.
    """
    # Sanitize filename to prevent path traversal
    filename = filename.replace("/", "_").replace("\\", "_").replace("..", "_")

    filepath = EXPORTS_DIR / filename

    if not filepath.exists():
        raise HTTPException(
            status_code=404,
            detail="File not found. It may have expired or already been downloaded.",
        )

    # Schedule file deletion after response is sent
    background_tasks.add_task(delete_file, filepath)

    return FileResponse(
        path=filepath,
        filename=filename,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
