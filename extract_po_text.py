
import pdfplumber
from pathlib import Path


# STEP 1: Locate the downloaded PDF
pdf_path = Path(
    "downloads/Purchase Order - P00003.pdf"
)


# STEP 2: Check whether the PDF exists
if not pdf_path.is_file():
    print("PDF file not found:", pdf_path)
    exit()


# STEP 3: Open the PDF
all_text = []

with pdfplumber.open(pdf_path) as pdf:

    print("Filename:", pdf_path.name)
    print("Number of pages:", len(pdf.pages))

    # STEP 4: Extract text from each page
    for page_number, page in enumerate(
        pdf.pages, start=1
    ):

        text = page.extract_text()

        print(f"\n--- PAGE {page_number} ---")

        if text and text.strip():
            print(text)
            all_text.append(text)

        else:
            print("No extractable text found.")


# STEP 5: Combine extracted text
full_text = "\n\n".join(all_text)

if not full_text.strip():
    print("Text extraction failed.")
    exit()


# STEP 6: Save extracted text locally
text_path = pdf_path.with_suffix(".txt")

text_path.write_text(
    full_text,
    encoding="utf-8"
)


# STEP 7: Display extraction summary
print("\n--- EXTRACTION SUMMARY ---")
print("Characters extracted:", len(full_text))
print("Text saved to:", text_path)

print("\nSUCCESS: PDF text extraction completed!")
