import os
import shutil
from fastapi import FastAPI, UploadFile, File, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from models import init_db, get_db, BatchHistory, CustomerRecord
from services import process_customer_excel_and_generate_ckyc

app = FastAPI(title="CKYC Bulk Upload Management Application")

# Mount directories
os.makedirs("uploads", exist_ok=True)
os.makedirs("generated_batches", exist_ok=True)

templates = Jinja2Templates(directory="templates")

# Initialize Database tables
init_db()


@app.get("/", response_class=HTMLResponse)
async def get_dashboard(request: Request, db: Session = Depends(get_db)):
    recent_batches = (
        db.query(BatchHistory).order_by(BatchHistory.created_at.desc()).limit(5).all()
    )
    total_batches = db.query(BatchHistory).count()
    total_customers = db.query(CustomerRecord).count()

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "recent_batches": recent_batches,
            "total_batches": total_batches,
            "total_customers": total_customers,
        },
    )


@app.post("/upload-master/", response_class=HTMLResponse)
async def upload_master(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename.endswith((".xlsx", ".xls")):
        raise HTTPException(
            status_code=400, detail="Only Excel files (.xlsx, .xls) are allowed."
        )

    upload_path = os.path.join("uploads", file.filename)
    with open(upload_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    zip_filename, record_count, batch_seq = (
        process_customer_excel_and_generate_ckyc(upload_path, db)
    )

    recent_batches = (
        db.query(BatchHistory).order_by(BatchHistory.created_at.desc()).limit(5).all()
    )
    total_batches = db.query(BatchHistory).count()
    total_customers = db.query(CustomerRecord).count()

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "message": f"Successfully processed batch U{batch_seq:05d} with {record_count} customer records!",
            "generated_file": zip_filename,
            "recent_batches": recent_batches,
            "total_batches": total_batches,
            "total_customers": total_customers,
        },
    )


@app.get("/batch-history/", response_class=HTMLResponse)
async def get_batch_history(request: Request, db: Session = Depends(get_db)):
    batches = (
        db.query(BatchHistory).order_by(BatchHistory.created_at.desc()).all()
    )
    return templates.TemplateResponse(
        request=request, name="batch_history.html", context={"batches": batches}
    )


@app.get("/download-batch/{filename}")
async def download_batch(filename: str):
    file_path = os.path.join("generated_batches", filename)
    if os.path.exists(file_path):
        return FileResponse(
            path=file_path, filename=filename, media_type="application/zip"
        )
    raise HTTPException(status_code=404, detail="Requested file not found.")


@app.get("/customers/{batch_seq}", response_class=HTMLResponse)
async def get_customers_by_batch(
    request: Request, batch_seq: int, db: Session = Depends(get_db)
):
    customers = (
        db.query(CustomerRecord)
        .filter(CustomerRecord.batch_seq_num == batch_seq)
        .all()
    )
    return templates.TemplateResponse(
        request=request,
        name="customer_view.html",
        context={"customers": customers, "batch_seq": batch_seq},
    )

import multiprocessing
import uvicorn

if __name__ == "__main__":
    multiprocessing.freeze_support()
    # Pass 'app' directly instead of the string "main:app"
    uvicorn.run(app, host="0.0.0.0", port=8000)