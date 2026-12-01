
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from ai_scanner import analyze_product_image
from database import initialize_database, get_product_by_code

app = FastAPI(
    title="Truth Checker API",
    description="AI-powered product verification system",
    version="1.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create the database tables when the backend starts.
initialize_database()


@app.get("/")
def home():
    return {
        "message": "Truth Checker backend is running!",
        "status": "success"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "application": "Truth Checker"
    }


# Central product barcode/code lookup.
@app.get("/products/{code}")
def lookup_product(code: str):
    if not code.strip():
        raise HTTPException(
            status_code=400,
            detail="Please provide a product code."
        )

    product = get_product_by_code(code)

    if product is None:
        return {
            "status": "success",
            "registered": False,
            "message": "This product code is not registered in the Truth Checker database.",
            "product": None
        }

    return {
        "status": "success",
        "registered": True,
        "message": "Product record found. This does not prove the physical item is genuine.",
        "product": product
    }


# Existing AI image-scanning endpoint.
@app.post("/scan")
async def scan_product(
    file: UploadFile = File(...),
    reference_file: UploadFile | None = File(None)
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a valid product image."
        )

    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="The product image is empty."
        )

    reference_bytes = None

    if reference_file is not None:
        if not reference_file.content_type or not reference_file.content_type.startswith("image/"):
            raise HTTPException(
                status_code=400,
                detail="Please upload a valid reference image."
            )

        reference_bytes = await reference_file.read()

        if not reference_bytes:
            raise HTTPException(
                status_code=400,
                detail="The reference image is empty."
            )

    try:
        result = analyze_product_image(
            image_bytes,
            mime_type=file.content_type,
            reference_image_bytes=reference_bytes,
            reference_mime_type=reference_file.content_type if reference_file else None
        )

        return {
            "status": "success",
            "message": "Product scan completed",
            "result": result
        }

    except Exception as error:
        print("Product scan error:", repr(error))
        raise HTTPException(
            status_code=502,
            detail="Product scanning failed. Please try again."
        )
