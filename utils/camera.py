import streamlit as st
import cv2
import logging
from utils.detection import process_frame

# Configure logging
logger = logging.getLogger(__name__)

# Function to start the camera
def start_camera(camera_url: str):
    if not st.session_state.camera_active:
        if camera_url:
            logger.info(f"Attempting to connect to camera: {camera_url}")
            st.session_state.video_capture = cv2.VideoCapture(camera_url)
            if st.session_state.video_capture.isOpened():
                st.session_state.camera_active = True
                logger.info("Camera connected successfully")
                st.sidebar.success("Camera connected!")
            else:
                logger.error(f"Failed to connect to camera: {camera_url}")
                st.sidebar.error("Could not connect to camera. Check the URL.")
        else:
            logger.warning("No camera URL provided")
            st.sidebar.error("Please enter a valid camera URL.")

# Function to stop the camera
def stop_camera():
    if st.session_state.camera_active and st.session_state.video_capture:
        st.session_state.video_capture.release()
        st.session_state.camera_active = False
        logger.info("Camera disconnected")
        st.sidebar.warning("Camera disconnected.")

# Function to take a photo
def take_photo():
    if hasattr(st.session_state, 'current_paper') and st.session_state.current_paper is not None:
        st.session_state.captured_images.append(st.session_state.current_paper)
        
        # Store page metadata
        if not hasattr(st.session_state, 'page_metadata'):
            st.session_state.page_metadata = []
        
        page_info = {
            'page_number': len(st.session_state.captured_images),
            'barcode': getattr(st.session_state, 'current_barcode', None),
            'timestamp': st.time()
        }
        st.session_state.page_metadata.append(page_info)
        
        # Set detected barcode for filename
        if hasattr(st.session_state, 'current_barcode') and st.session_state.current_barcode:
            st.session_state.detected_barcode = st.session_state.current_barcode
        
        logger.info(f"Page {len(st.session_state.captured_images)} captured with barcode: {page_info['barcode']}")
        st.sidebar.success(f"Page {len(st.session_state.captured_images)} captured!")
    else:
        logger.warning("No paper detected - cannot capture photo")
        st.sidebar.warning("No paper detected in frame!")