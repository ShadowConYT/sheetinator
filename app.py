import streamlit as st
from PIL import Image
import io
import os
import cv2
import numpy as np
from imutils.perspective import four_point_transform


st.set_page_config(page_title="Sheetinator — Scan to PDF", layout="wide")

st.title("Sheetinator — Scan multiple pages and save as PDF")


def ensure_state():
    if 'pages' not in st.session_state:
        st.session_state['pages'] = []
    if 'seen_files' not in st.session_state:
        st.session_state['seen_files'] = set()


# Helper to get bytes from a PIL image
def _bytes_from_pil(pil_img: Image.Image, fmt='JPEG'):
    buf = io.BytesIO()
    pil_img.save(buf, format=fmt)
    return buf.getvalue()


# --- OpenCV helpers for document detection & perspective correction ---
def pil_to_cv2(pil_img: Image.Image):
    arr = np.array(pil_img)
    # RGB to BGR
    if arr.ndim == 3:
        return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    else:
        return arr


def cv2_to_pil(cv_img):
    # BGR to RGB
    if cv_img.ndim == 3:
        cv_img = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
    return Image.fromarray(cv_img)


def detect_document_contour(cv_img):
    """Return a 4x2 contour (np.array) if found, otherwise None."""
    h, w = cv_img.shape[:2]
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edged = cv2.Canny(blur, 50, 150)

    contours, _ = cv2.findContours(edged.copy(), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:10]

    for cnt in contours:
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
        if len(approx) == 4:
            # check area is reasonable
            area = cv2.contourArea(approx)
            if area > 0.05 * (w * h):
                return approx.reshape(4, 2)
    return None


def draw_contour_overlay(cv_img, pts):
    overlay = cv_img.copy()
    if pts is not None:
        pts_int = pts.reshape((-1, 1, 2)).astype(int)
        cv2.polylines(overlay, [pts_int], isClosed=True, color=(0, 255, 0), thickness=4)
    return overlay


def auto_crop_pil(pil_img: Image.Image):
    """Detect document in PIL image, return (cropped_pil, overlay_pil, detected_flag)."""
    cv_img = pil_to_cv2(pil_img)
    pts = detect_document_contour(cv_img)
    overlay = draw_contour_overlay(cv_img, pts)
    if pts is not None:
        try:
            warped = four_point_transform(cv_img, pts)
            cropped_pil = cv2_to_pil(warped)
            return cropped_pil, cv2_to_pil(overlay), True
        except Exception:
            return pil_img, cv2_to_pil(overlay), False
    else:
        return pil_img, cv2_to_pil(overlay), False

# ---------------------------------------------------------------------


def add_image_bytes(b: bytes, name: str = None):
    try:
        img = Image.open(io.BytesIO(b))
        # normalize to RGB for PDF
        img = img.convert('RGB')
    except Exception as e:
        st.error(f"Failed to read image: {e}")
        return False

    key = (name or str(len(st.session_state['pages'])), len(b))
    if key in st.session_state['seen_files']:
        return False

    st.session_state['pages'].append(img)
    st.session_state['seen_files'].add(key)
    return True


def remove_page(idx: int):
    try:
        st.session_state['pages'].pop(idx)
    except Exception:
        pass


def clear_pages():
    st.session_state['pages'] = []
    st.session_state['seen_files'] = set()


def make_pdf_bytes(images):
    if not images:
        return None
    buf = io.BytesIO()
    # first image then append rest
    first, rest = images[0], images[1:]
    first.save(buf, format='PDF', save_all=True, append_images=rest)
    buf.seek(0)
    return buf


ensure_state()

left, right = st.columns([2, 1])

with left:
    st.header("Capture or upload pages")

    camera_file = st.camera_input("Use your camera to capture a page")

    uploaded = st.file_uploader("Or upload image files (multiple)", type=['png', 'jpg', 'jpeg', 'webp', 'tiff'], accept_multiple_files=True)

    autodetect = st.checkbox("Auto-detect & crop document (show perimeter overlay)", value=True)

    # handle camera capture
    if camera_file is not None:
        raw_bytes = camera_file.getvalue()
        pil = Image.open(io.BytesIO(raw_bytes))
        pil = pil.convert('RGB')
        if autodetect:
            cropped, overlay_pil, detected = auto_crop_pil(pil)
            # show overlay and indicate detection
            if detected:
                st.image(overlay_pil, caption="Detected perimeter (overlay)")
            else:
                st.info("No document perimeter detected; using original capture.")
            added = add_image_bytes(_bytes_from_pil(cropped), name=getattr(camera_file, 'name', 'camera'))
        else:
            added = add_image_bytes(raw_bytes, name=getattr(camera_file, 'name', 'camera'))

        if added:
            st.success("Captured page added")

    # handle uploads
    if uploaded:
        added_any = False
        for f in uploaded:
            try:
                data = f.getvalue()
            except Exception:
                data = None
            if data:
                pil = Image.open(io.BytesIO(data)).convert('RGB')
                if autodetect:
                    cropped, overlay_pil, detected = auto_crop_pil(pil)
                    if detected:
                        st.image(overlay_pil, caption=f"Detected perimeter for {f.name}")
                        to_add = _bytes_from_pil(cropped)
                    else:
                        st.info(f"No document detected in {f.name}; using original image.")
                        to_add = data
                else:
                    to_add = data

                if add_image_bytes(to_add, name=f.name):
                    added_any = True

        if added_any:
            st.success("Uploaded pages added")

    st.markdown("---")
    st.write("Preview of scanned pages (you can remove individual pages)")

    # Preview pages
    pages = st.session_state['pages']
    if pages:
        for i, img in enumerate(list(pages)):
            c1, c2 = st.columns([6, 1])
            with c1:
                st.image(img, caption=f"Page {i+1}", use_column_width=True)
            with c2:
                if st.button("Remove", key=f"remove_{i}"):
                    remove_page(i)
                    st.experimental_rerun()

    else:
        st.info("No pages yet. Capture from camera or upload image files.")

with right:
    st.header("Save PDF")
    filename = st.text_input("PDF filename (without extension)", value="scanned_document")
    save_locally = st.checkbox("Also save PDF to output/ folder on server", value=True)

    if st.button("Save PDF"):
        if not st.session_state['pages']:
            st.warning("No pages to save. Capture or upload at least one page.")
        else:
            pdf_bytes = make_pdf_bytes(st.session_state['pages'])
            if pdf_bytes is None:
                st.error("Failed to create PDF")
            else:
                download_name = f"{filename}.pdf"
                st.success("PDF ready — click to download")
                st.download_button(label="Download PDF", data=pdf_bytes, file_name=download_name, mime='application/pdf')

                if save_locally:
                    os.makedirs('output', exist_ok=True)
                    path = os.path.join('output', download_name)
                    try:
                        with open(path, 'wb') as f:
                            f.write(pdf_bytes.getbuffer())
                        st.write(f"Saved to `{path}` on server")
                    except Exception as e:
                        st.error(f"Failed to save locally: {e}")

                # After saving, offer an option to clear
                if st.button("Clear scanned pages after saving"):
                    clear_pages()
                    st.experimental_rerun()

    st.markdown("---")
    st.write("Other actions")
    if st.button("Clear all pages"):
        clear_pages()
        st.experimental_rerun()

    st.markdown("---")
    st.write("Tips:")
    st.write("- Use the camera to quickly capture each page, press Save PDF only when you want to stitch them all.")
    st.write("- You can upload multiple images at once. The order in the preview is the order in the output PDF.")


st.markdown("---")
st.caption("Built with Streamlit — press ⌘+R to refresh the app if you change files")
