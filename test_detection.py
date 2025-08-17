#!/usr/bin/env python3
"""
Test script for barcode detection functionality
"""
import cv2
import numpy as np
from utils.detection import process_frame
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_with_sample_image():
    """Test barcode detection with existing sample images"""
    sample_files = [
        "barcode.jpg",
        "barcode_cropped.jpg", 
        "test.jpeg"
    ]
    
    for filename in sample_files:
        try:
            logger.info(f"Testing with {filename}")
            frame = cv2.imread(filename)
            if frame is not None:
                barcode_value, paper_image, annotated_frame = process_frame(frame)
                
                print(f"📁 File: {filename}")
                print(f"🔍 Barcode: {barcode_value or 'None detected'}")
                print(f"📄 Paper: {'Detected' if paper_image is not None else 'Not detected'}")
                print("-" * 50)
                
                # Save annotated result for inspection
                if annotated_frame is not None:
                    output_name = f"test_result_{filename}"
                    cv2.imwrite(output_name, annotated_frame)
                    print(f"💾 Saved result to {output_name}")
                    
            else:
                print(f"❌ Could not load {filename}")
                
        except Exception as e:
            logger.error(f"Error processing {filename}: {str(e)}")

if __name__ == "__main__":
    print("🧪 Testing Barcode Detection System")
    print("=" * 50)
    test_with_sample_image()
    print("\n✅ Test completed!")
