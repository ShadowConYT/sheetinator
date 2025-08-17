import cv2
import numpy as np
import logging
from pyzbar.pyzbar import decode as pyzbar_decode
from typing import Tuple, Optional, List

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def detect_barcode(frame: np.ndarray) -> Tuple[Optional[str], np.ndarray]:
    """
    Detects barcodes in the frame, draws borders around them, and returns the decoded value.
    
    Args:
        frame: Input image frame
        
    Returns:
        Tuple of (barcode_value, frame_with_borders)
    """
    try:
        # Decode barcodes
        barcodes = pyzbar_decode(frame)
        frame_with_borders = frame.copy()
        barcode_value = None
        
        logger.info(f"Found {len(barcodes)} barcode(s) in frame")
        
        for barcode in barcodes:
            # Extract barcode data
            barcode_data = barcode.data.decode('utf-8')
            barcode_type = barcode.type
            
            logger.info(f"Detected {barcode_type}: {barcode_data}")
            
            # Get barcode coordinates
            (x, y, w, h) = barcode.rect
            
            # Draw rectangle around barcode
            cv2.rectangle(frame_with_borders, (x, y), (x + w, y + h), (0, 255, 0), 3)
            
            # Add label
            label = f"{barcode_type}: {barcode_data}"
            cv2.putText(frame_with_borders, label, (x, y - 10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # Use the first barcode as filename
            if barcode_value is None:
                barcode_value = barcode_data
                
        return barcode_value, frame_with_borders
        
    except Exception as e:
        logger.error(f"Error in barcode detection: {str(e)}")
        return None, frame

def detect_paper(frame: np.ndarray) -> Tuple[Optional[np.ndarray], np.ndarray]:
    """
    Detects A4-sized white paper in the frame and highlights it with a border.
    
    Args:
        frame: Input image frame
        
    Returns:
        Tuple of (cropped_paper, frame_with_borders)
    """
    try:
        # Convert to grayscale for processing
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        frame_with_borders = frame.copy()
        
        # Apply Gaussian blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Apply adaptive thresholding to find white areas
        thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                     cv2.THRESH_BINARY, 11, 2)
        
        # Find contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        logger.info(f"Found {len(contours)} contours")
        
        # Filter contours by area and aspect ratio (A4 paper characteristics)
        paper_contour = None
        min_area = frame.shape[0] * frame.shape[1] * 0.1  # At least 10% of frame
        
        for contour in contours:
            area = cv2.contourArea(contour)
            
            if area > min_area:
                # Approximate contour to polygon
                perimeter = cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
                
                # Check if it's roughly rectangular (4 corners)
                if len(approx) == 4:
                    # Calculate aspect ratio
                    x, y, w, h = cv2.boundingRect(approx)
                    aspect_ratio = float(w) / h
                    
                    # A4 paper aspect ratio is approximately 1.41 (210/297)
                    if 0.7 < aspect_ratio < 1.8:  # Allow some tolerance
                        paper_contour = approx
                        logger.info(f"Found paper contour - Area: {area}, Aspect ratio: {aspect_ratio:.2f}")
                        break
        
        if paper_contour is not None:
            # Draw border around detected paper
            cv2.drawContours(frame_with_borders, [paper_contour], -1, (255, 0, 0), 3)
            
            # Add label
            cv2.putText(frame_with_borders, "Paper Detected", 
                       (paper_contour[0][0][0], paper_contour[0][0][1] - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
            
            # Extract and straighten the paper
            cropped_paper = extract_paper_region(frame, paper_contour)
            return cropped_paper, frame_with_borders
        else:
            logger.warning("No paper detected in frame")
            return None, frame_with_borders
            
    except Exception as e:
        logger.error(f"Error in paper detection: {str(e)}")
        return None, frame

def extract_paper_region(frame: np.ndarray, contour: np.ndarray) -> np.ndarray:
    """
    Extracts and applies perspective correction to the detected paper region.
    
    Args:
        frame: Original image frame
        contour: Paper contour points
        
    Returns:
        Cropped and straightened paper image
    """
    try:
        # Reshape contour points
        paper_points = contour.reshape(4, 2).astype(np.float32)
        
        # Order points: top-left, top-right, bottom-right, bottom-left
        rect = np.zeros((4, 2), dtype=np.float32)
        s = paper_points.sum(axis=1)
        rect[0] = paper_points[np.argmin(s)]  # top-left
        rect[2] = paper_points[np.argmax(s)]  # bottom-right
        diff = np.diff(paper_points, axis=1)
        rect[1] = paper_points[np.argmin(diff)]  # top-right
        rect[3] = paper_points[np.argmax(diff)]  # bottom-left
        
        # Calculate dimensions for A4 proportions
        (tl, tr, br, bl) = rect
        widthA = np.linalg.norm(br - bl)
        widthB = np.linalg.norm(tr - tl)
        maxWidth = max(int(widthA), int(widthB))
        
        heightA = np.linalg.norm(tr - br)
        heightB = np.linalg.norm(tl - bl)
        maxHeight = max(int(heightA), int(heightB))
        
        # Ensure A4 proportions (maintain aspect ratio)
        if maxWidth / maxHeight > 1.41:  # Too wide
            maxWidth = int(maxHeight * 1.41)
        else:  # Too tall
            maxHeight = int(maxWidth / 1.41)
        
        # Define destination points
        dst = np.array([
            [0, 0],
            [maxWidth - 1, 0],
            [maxWidth - 1, maxHeight - 1],
            [0, maxHeight - 1]
        ], dtype=np.float32)
        
        # Apply perspective transformation
        M = cv2.getPerspectiveTransform(rect, dst)
        warped = cv2.warpPerspective(frame, M, (maxWidth, maxHeight))
        
        logger.info(f"Extracted paper region: {maxWidth}x{maxHeight}")
        return warped
        
    except Exception as e:
        logger.error(f"Error extracting paper region: {str(e)}")
        return frame

def process_frame(frame: np.ndarray) -> Tuple[Optional[str], Optional[np.ndarray], np.ndarray]:
    """
    Main processing function that detects both barcodes and paper in a frame.
    
    Args:
        frame: Input image frame
        
    Returns:
        Tuple of (barcode_value, cropped_paper, annotated_frame)
    """
    try:
        # Detect barcode first
        barcode_value, frame_with_barcode = detect_barcode(frame)
        
        # Detect paper
        cropped_paper, frame_with_paper = detect_paper(frame_with_barcode)
        
        return barcode_value, cropped_paper, frame_with_paper
        
    except Exception as e:
        logger.error(f"Error in frame processing: {str(e)}")
        return None, None, frame
