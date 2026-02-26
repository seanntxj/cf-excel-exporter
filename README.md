# cf-excel-exporter

A lightweight CloudFoundry microservice that converts JSON data to downloadable CSV files.

**Tech Stack:** Python 3.12 | FastAPI | Uvicorn | CloudFoundry

## Features

- Convert JSON arrays to CSV with a single API call
- Temporary download URLs (60-second expiry)
- One-time download (file deleted after retrieval)
- Input validation and path traversal protection
- Simple CloudFoundry deployment script

## Quick Start

### Prerequisites

- Python 3.12+
- [UV package manager](https://docs.astral.sh/uv/) (recommended) or pip

### Local Development

```bash
# Install dependencies
uv sync

# Run the server
uv run python start.py
```

Server runs at `http://localhost:8000`

### CloudFoundry Deployment

```bash
# Ensure you're logged into CF CLI
cf login

# Deploy the app
python push_to_cloudfoundry.py
```

The script generates all required CF files (`manifest.yml`, `requirements.txt`, `runtime.txt`) and cleans up after deployment.

## API Usage

### POST /export-csv

Create a CSV file from JSON data.

**Request:**

```json
{
  "filename": "my-report",
  "data": [
    {"name": "Alice", "email": "alice@example.com", "age": 30},
    {"name": "Bob", "email": "bob@example.com", "age": 25}
  ]
}
```

**Response:**

```json
{
  "success": true,
  "download_url": "http://localhost:8000/download/my-report_a1b2c3d4.csv",
  "filename": "my-report_a1b2c3d4.csv",
  "expires_in_seconds": 60
}
```

### GET /download/{filename}

Download the generated CSV file. The file is automatically deleted after download.

Returns `404` if the file doesn't exist or has expired.

## Using with Postman

1. Create a new **POST** request to `http://localhost:8000/export-csv`
2. Go to **Headers** tab and add: `Content-Type: application/json`
3. Go to **Body** tab, select **raw** and **JSON**, then enter your data:
   ```json
   {
     "filename": "test-export",
     "data": [
       {"id": 1, "product": "Widget", "price": 9.99},
       {"id": 2, "product": "Gadget", "price": 19.99}
     ]
   }
   ```
4. Click **Send** and copy the `download_url` from the response
5. Open the URL in a browser or create a new **GET** request to download the CSV

**Tip:** For deployed apps, replace `localhost:8000` with your CF app URL.

## Configuration

### Deployment Settings (push_to_cloudfoundry.py)

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_NAME` | `python-csv-exporter` | CloudFoundry app name |
| `PYTHON_VERSION` | `3.12.10` | Python runtime version |
| `MEMORY` | `256M` | Memory allocation |
| `DISK_QUOTA` | `512M` | Disk allocation |
| `INSTANCES` | `1` | Number of instances (keep at 1 for local file storage) |

### Application Constants (main.py)

| Constant | Default | Description |
|----------|---------|-------------|
| `FILE_EXPIRY_SECONDS` | `60` | Seconds before files are cleaned up |
| `EXPORTS_DIR` | `exports/` | Directory for generated CSV files |

## Project Structure

```
├── main.py                  # FastAPI application with API endpoints
├── start.py                 # Entry point for CloudFoundry deployment
├── push_to_cloudfoundry.py  # Deployment automation script
├── pyproject.toml           # Project dependencies (FastAPI, Uvicorn)
├── uv.lock                  # Dependency lock file
└── .python-version          # Python version specification
```

## License

This project is licensed under the MIT License.
