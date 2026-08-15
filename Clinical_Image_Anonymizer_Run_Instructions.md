# Clinical Image Anonymizer: Run Instructions

## 1. GUI

### From Windows Start Menu

```text
Clinical Image Anonymizer
```

### From PowerShell

```powershell
& "C:\Program Files\Clinical Image Anonymizer\Clinical Image Anonymizer.exe"
```

### Source/build fallback

```powershell
cd C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer
& ".\dist\Clinical Image Anonymizer\Clinical Image Anonymizer.exe"
```

## 2. CLI

### Check CLI

```powershell
clinical-image-anonymizer.exe --version
```

```powershell
clinical-image-anonymizer.exe --help
```

### Basic batch anonymization

```powershell
clinical-image-anonymizer.exe --input "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\data\test_images" --output "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\outputs\cli_demo"
```

### With filename prefix

```powershell
clinical-image-anonymizer.exe --input "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\data\test_images" --output "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\outputs\cli_demo_prefix" --prefix Anon_
```

### With randomized output order

```powershell
clinical-image-anonymizer.exe --input "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\data\test_images" --output "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\outputs\cli_demo_random" --prefix Anon_ --randomize
```

### With black rectangle censoring

```powershell
clinical-image-anonymizer.exe --input "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\data\test_images" --output "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\outputs\cli_demo_rect" --rects "[[10,10,100,100]]"
```

### With workers

```powershell
clinical-image-anonymizer.exe --input "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\data\test_images" --output "C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\outputs\cli_demo_workers" --prefix Anon_ --workers 2
```

## 3. REST API

### Start API server

```powershell
clinical-image-anonymizer-api.exe --host 127.0.0.1 --port 8000
```

Keep this PowerShell window open.

### Open API documentation

Open another PowerShell window:

```powershell
start http://127.0.0.1:8000/docs
```

### Health check

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

### Version check

```powershell
Invoke-RestMethod http://127.0.0.1:8000/version
```

### Show available API endpoints

```powershell
(Invoke-RestMethod http://127.0.0.1:8000/openapi.json).paths.PSObject.Properties.Name
```

### Use batch anonymization endpoint

Open:

```text
http://127.0.0.1:8000/docs
```

Then:

```text
/anonymize-batch > Try it out > fill input/output paths > Execute
```

Use these demo paths:

```text
Input:  C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\data\test_images
Output: C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\outputs\api_demo
```

## 4. Demo folders

### Input images

```text
C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\data\test_images
```

### Output folder

```text
C:\Users\rga580\KronoX-Projects\clinical-image-anonymizer\outputs
```
