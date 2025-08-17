import streamlit as st
from PIL import Image
import io, cv2
import logging
import re
from datetime import datetime

# Configure logging
logger = logging.getLogger(__name__)

def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename by removing invalid characters and limiting length.
    """
    # Remove invalid characters
    sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Limit length
    if len(sanitized) > 50:
        sanitized = sanitized[:50]
    # Ensure it's not empty
    if not sanitized.strip():
        sanitized = f"document_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    return sanitized.strip()

def save_pdf():
    """
    Save captured images as PDF with barcode-based filename or manual input.
    """
    if st.session_state.captured_images:
        # Get filename from barcode or manual input
        filename = "scanned_document"
        
        if hasattr(st.session_state, 'detected_barcode') and st.session_state.detected_barcode:
            filename = sanitize_filename(st.session_state.detected_barcode)
            logger.info(f"Using barcode value as filename: {filename}")
        elif hasattr(st.session_state, 'manual_filename') and st.session_state.manual_filename:
            filename = sanitize_filename(st.session_state.manual_filename)
            logger.info(f"Using manual filename: {filename}")
        else:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"document_{timestamp}"
            logger.info(f"Using default filename: {filename}")
        
        # Convert images to PIL format
        images_to_save = [Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)) for img in st.session_state.captured_images]
        
        # Save PDF to a bytes buffer
        pdf_bytes = io.BytesIO()
        images_to_save[0].save(pdf_bytes, save_all=True, append_images=images_to_save[1:], format="PDF")
        
        # Create download button
        st.download_button(
            label=f"Download PDF ({len(st.session_state.captured_images)} pages)",
            data=pdf_bytes.getvalue(),
            file_name=f"{filename}.pdf",
            mime="application/pdf"
        )
        
        logger.info(f"PDF created with {len(st.session_state.captured_images)} pages, filename: {filename}.pdf")
        
        # Clear captured images after download
        st.session_state.captured_images = []
        st.session_state.page_metadata = []
        if hasattr(st.session_state, 'manual_filename'):
            st.session_state.manual_filename = ""
        st.sidebar.success(f"PDF '{filename}.pdf' created and downloaded!")

def delete_page(page_index: int):
    """
    Delete a specific page from captured images.
    """
    if 0 <= page_index < len(st.session_state.captured_images):
        removed_page = st.session_state.captured_images.pop(page_index)
        if hasattr(st.session_state, 'page_metadata') and page_index < len(st.session_state.page_metadata):
            st.session_state.page_metadata.pop(page_index)
        logger.info(f"Deleted page {page_index + 1}")
        st.rerun()
