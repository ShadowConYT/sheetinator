import streamlit as st
import logging
import time
from utils.camera import start_camera, stop_camera, take_photo
from utils.pdfer import save_pdf, delete_page
from utils.detection import process_frame

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="Barcode Document Scanner", layout="wide")
st.title("📄 Barcode Document Scanner")
st.caption("Automatically detects barcodes for filenames and captures A4 paper documents")

# Initialize session state variables
if 'camera_active' not in st.session_state:
    st.session_state.camera_active = False
if 'captured_images' not in st.session_state:
    st.session_state.captured_images = []
if 'page_metadata' not in st.session_state:
    st.session_state.page_metadata = []
if 'video_capture' not in st.session_state:
    st.session_state.video_capture = None
if 'current_barcode' not in st.session_state:
    st.session_state.current_barcode = None
if 'current_paper' not in st.session_state:
    st.session_state.current_paper = None
if 'detected_barcode' not in st.session_state:
    st.session_state.detected_barcode = None
if 'manual_filename' not in st.session_state:
    st.session_state.manual_filename = ""

# Sidebar controls
st.sidebar.header("📹 Camera Controls")
camera_url = st.sidebar.text_input(
    "Camera URL", 
    value="http://192.168.1.100:4747/video",
    help="Enter your mobile camera URL (e.g., from IP Webcam app)"
)

# Camera buttons
col1, col2 = st.sidebar.columns(2)
with col1:
    st.button(
        "▶️ Start", 
        on_click=lambda: start_camera(camera_url), 
        type="primary", 
        disabled=st.session_state.camera_active,
        use_container_width=True
    )
with col2:
    st.button(
        "⏹️ Stop", 
        on_click=stop_camera, 
        type="secondary", 
        disabled=not st.session_state.camera_active,
        use_container_width=True
    )

st.sidebar.markdown("---")

# Capture controls
st.sidebar.header("📸 Capture Controls")
st.button(
    "📷 Take Photo", 
    on_click=take_photo, 
    disabled=not st.session_state.camera_active or st.session_state.current_paper is None,
    help="Capture the detected paper document",
    use_container_width=True
)

# Filename controls
st.sidebar.header("📝 Filename Settings")
if st.session_state.detected_barcode:
    st.sidebar.success(f"📊 Barcode detected: {st.session_state.detected_barcode}")
    st.sidebar.info("Will use barcode value as filename")
else:
    st.sidebar.warning("📊 No barcode detected")
    st.session_state.manual_filename = st.sidebar.text_input(
        "Manual filename",
        value=st.session_state.manual_filename,
        help="Enter filename if barcode cannot be read"
    )

# PDF controls
st.sidebar.markdown("---")
st.sidebar.header("📄 PDF Controls")
if st.session_state.captured_images:
    st.sidebar.info(f"📄 {len(st.session_state.captured_images)} page(s) captured")
    st.button(
        "💾 Generate PDF", 
        on_click=save_pdf, 
        type="primary",
        use_container_width=True
    )
else:
    st.sidebar.info("No pages captured yet")

# Main content area
col1, col2 = st.columns(2)

# Initialize current state
st.session_state.current_barcode = None
st.session_state.current_paper = None

if st.session_state.camera_active:
    # Camera feed processing
    with col1:
        st.subheader("📹 Live Camera Feed")
        camera_placeholder = st.empty()
    
    with col2:
        st.subheader("🎯 Detection Results")
        detection_placeholder = st.empty()
        status_placeholder = st.empty()
    
    # Process camera frames
    frame_count = 0
    while st.session_state.camera_active:
        ret, frame = st.session_state.video_capture.read()
        if not ret:
            logger.error("Failed to read frame from camera")
            st.sidebar.error("📹 Camera feed lost! Stopping...")
            st.session_state.camera_active = False
            break

        frame_count += 1
        
        # Process every frame but log every 30 frames to avoid spam
        if frame_count % 30 == 0:
            logger.info(f"Processing frame {frame_count}")
        
        # Detect barcode and paper
        barcode_value, paper_image, annotated_frame = process_frame(frame)
        
        # Update session state
        st.session_state.current_barcode = barcode_value
        st.session_state.current_paper = paper_image
        
        # Update detected barcode for filename (only if not already set)
        if barcode_value and not st.session_state.detected_barcode:
            st.session_state.detected_barcode = barcode_value
            logger.info(f"New barcode detected for filename: {barcode_value}")
        
        # Display camera feed
        camera_placeholder.image(
            annotated_frame, 
            channels="BGR", 
            use_container_width=True,
            caption="Live feed with barcode (green) and paper (blue) detection"
        )
        
        # Display detection results
        if paper_image is not None:
            detection_placeholder.image(
                paper_image,
                channels="BGR",
                use_container_width=True,
                caption="📄 Detected Paper Document"
            )
            
            status_text = "✅ **Paper detected!**"
            if barcode_value:
                status_text += f"\n🔍 **Barcode:** `{barcode_value}`"
            else:
                status_text += "\n⚠️ **No barcode detected**"
            
            status_placeholder.success(status_text)
        else:
            detection_placeholder.info("📄 Position A4 paper in camera view...")
            status_placeholder.warning("⚠️ No paper detected in frame")
        
        # Small delay to prevent overwhelming the UI
        time.sleep(0.1)
    
    if not st.session_state.camera_active:
        stop_camera()

else:
    # Camera not active - show instructions
    with col1:
        st.info("""
        ### 📱 Setup Instructions
        1. Install IP Webcam app on your phone
        2. Start the server and note the URL
        3. Enter the URL above and click "Start"
        4. Position documents with barcodes in view
        """)
    
    with col2:
        st.info("""
        ### 🎯 Detection Features
        - **Barcode Detection**: Automatically reads barcodes for filenames
        - **Paper Detection**: Highlights A4-sized documents
        - **Auto Cropping**: Extracts and straightens paper
        - **Page Management**: Add/delete pages before PDF creation
        """)

# Display captured pages with management options
if st.session_state.captured_images:
    st.markdown("---")
    st.subheader(f"📄 Captured Pages ({len(st.session_state.captured_images)})")
    
    # Create columns for page display
    cols_per_row = 3
    for i in range(0, len(st.session_state.captured_images), cols_per_row):
        cols = st.columns(cols_per_row)
        
        for j in range(cols_per_row):
            idx = i + j
            if idx < len(st.session_state.captured_images):
                with cols[j]:
                    img = st.session_state.captured_images[idx]
                    
                    # Get page metadata
                    page_info = ""
                    if idx < len(st.session_state.page_metadata):
                        metadata = st.session_state.page_metadata[idx]
                        if metadata.get('barcode'):
                            page_info = f"🔍 {metadata['barcode']}"
                        else:
                            page_info = "📄 No barcode"
                    
                    st.image(
                        img, 
                        channels="BGR", 
                        caption=f"Page {idx + 1}",
                        use_container_width=True
                    )
                    
                    if page_info:
                        st.caption(page_info)
                    
                    # Delete button for each page
                    if st.button(f"🗑️ Delete", key=f"delete_{idx}", use_container_width=True):
                        delete_page(idx)
                        st.rerun()

# Footer with logging info
with st.expander("🔧 Debug Information"):
    st.json({
        "camera_active": st.session_state.camera_active,
        "captured_pages": len(st.session_state.captured_images),
        "current_barcode": st.session_state.current_barcode,
        "detected_barcode": st.session_state.detected_barcode,
        "manual_filename": st.session_state.manual_filename,
        "paper_detected": st.session_state.current_paper is not None
    })
