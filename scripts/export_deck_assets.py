"""
Export Final Prototype Submission Deck to PDF and 1080p PNG images for the web portal.
"""
import os
import sys
import shutil

def export_deck():
    base_dir = os.path.abspath(".")
    pptx_path = os.path.join(base_dir, "output", "Final Prototype Submission Deck _ Startup Buildathon.pptx")
    pdf_path = os.path.join(base_dir, "output", "Final Prototype Submission Deck _ Startup Buildathon.pdf")
    slides_dir = os.path.join(base_dir, "website", "images", "slides")
    os.makedirs(slides_dir, exist_ok=True)

    # Copy PPTX to website directory
    web_pptx = os.path.join(base_dir, "website", "pitch-deck.pptx")
    shutil.copy2(pptx_path, web_pptx)
    print(f"Copied PPTX to {web_pptx}")

    try:
        import win32com.client
        import pythoncom

        pythoncom.CoInitialize()
        ppt_app = win32com.client.Dispatch("PowerPoint.Application")
        presentation = ppt_app.Presentations.Open(pptx_path, WithWindow=False)

        # 1. Export PDF (32 is ppSaveAsPDF)
        presentation.SaveAs(pdf_path, 32)
        print(f"Exported PDF to {pdf_path}")

        # Copy PDF to website
        web_pdf = os.path.join(base_dir, "website", "pitch-deck.pdf")
        shutil.copy2(pdf_path, web_pdf)
        print(f"Copied PDF to {web_pdf}")

        # 2. Export each slide as high-res PNG (1920x1080)
        slide_count = presentation.Slides.Count
        print(f"Exporting {slide_count} slides to PNG...")
        for i in range(1, slide_count + 1):
            slide = presentation.Slides(i)
            png_name = f"slide_{i}.png"
            png_path = os.path.join(slides_dir, png_name)
            slide.Export(png_path, "PNG", 1920, 1080)
            print(f"  Exported Slide {i} -> {png_name}")

        presentation.Close()
        ppt_app.Quit()
        print("PowerPoint export completed successfully.")
    except Exception as exc:
        print(f"Error during PowerPoint COM export: {exc}", file=sys.stderr)

if __name__ == "__main__":
    export_deck()
