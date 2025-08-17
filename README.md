# 📄 Barcode Document Scanner

A Streamlit-based document scanner that automatically detects barcodes for filenames and captures A4 paper documents with intelligent processing.

## 🌟 Features

### 📊 Barcode Detection

- **Automatic Detection**: Scans for barcodes/QR codes in real-time
- **Visual Feedback**: Green borders around detected barcodes
- **Filename Generation**: Uses barcode content as PDF filename
- **Manual Fallback**: Enter custom filename if no barcode detected

### 📄 Document Detection

- **Paper Recognition**: Automatically detects A4-sized white paper
- **Visual Highlighting**: Blue borders around detected documents
- **Auto-Cropping**: Extracts and straightens the paper region
- **Perspective Correction**: Corrects skewed documents

### 📱 Mobile Integration

- **IP Camera Support**: Connect using mobile camera apps
- **Real-time Processing**: Live feed with instant detection
- **Easy Setup**: Works with IP Webcam and similar apps

### 📑 Page Management

- **Multi-page Capture**: Scan multiple documents
- **Page Preview**: View all captured pages
- **Delete Pages**: Remove unwanted pages before PDF creation
- **Smart Naming**: Automatic filename from first detected barcode

## 🚀 Quick Start

### Prerequisites

```bash
# Install system dependencies (macOS)
brew install zbar

# Install conda environment with zbar
conda install -c conda-forge zbar
```

### Installation

```bash
# Clone/navigate to project directory
cd sheetinator

# Install Python packages
pip install -r requirements.txt
```

### Usage

```bash
# Run the application
streamlit run app.py
```

## 📱 Mobile Camera Setup

### Using IP Webcam (Android)

1. Install "IP Webcam" from Google Play Store
2. Open the app and tap "Start server"
3. Note the URL displayed (e.g., `http://192.168.1.100:8080`)
4. In the app, enter: `http://192.168.1.100:8080/video`

### Using other camera apps

- Most IP camera apps work with `/video` endpoint
- Some may require `/mjpeg` or `/stream` endpoint
- Check app documentation for streaming URL format

## 🎯 How It Works

### Detection Pipeline

1. **Frame Capture**: Gets video frame from mobile camera
2. **Barcode Scanning**: Uses pyzbar to detect and decode barcodes
3. **Paper Detection**: Uses OpenCV to find A4-sized white rectangles
4. **Visual Feedback**: Draws borders around detected objects
5. **Perspective Correction**: Straightens and crops paper documents

### Processing Flow

```
Mobile Camera → IP Stream → Barcode Detection → Paper Detection → User Capture → PDF Generation
```

## 📋 Requirements

### Python Packages

- `streamlit`: Web app framework
- `opencv-python`: Computer vision processing
- `pyzbar`: Barcode/QR code reading
- `pillow`: Image processing
- `numpy`: Numerical operations

### System Dependencies

- `zbar`: Barcode reading library (via brew/conda)

## 🛠️ Configuration

### Camera Settings

- **URL Format**: `http://[IP]:[PORT]/video`
- **Resolution**: Automatically handled by OpenCV
- **Frame Rate**: Optimized for real-time processing

### Detection Parameters

- **Barcode Types**: All pyzbar-supported formats (Code128, QR, etc.)
- **Paper Size**: Optimized for A4 (210×297mm ratio)
- **Min Area**: 10% of frame for paper detection

## 🐛 Troubleshooting

### Common Issues

#### "Unable to find zbar shared library"

```bash
# macOS solution
brew install zbar
# or use conda
conda install -c conda-forge zbar
```

#### Camera connection fails

- Check IP address and port
- Ensure phone and computer on same WiFi
- Try different camera apps
- Test URL in browser first

#### No barcode detected

- Ensure good lighting
- Try different barcode formats
- Clean camera lens
- Move closer to barcode

#### Paper not detected

- Use white/light colored paper
- Ensure good contrast with background
- Check paper is roughly A4 size
- Improve lighting conditions

## 📊 Logging

The app includes comprehensive logging:

- **INFO**: Normal operations and detections
- **WARNING**: Missing components or failed detections
- **ERROR**: System errors and failures

View logs in the "Debug Information" section of the app.

## 🔄 Development

### Project Structure

```
sheetinator/
├── app.py                 # Main Streamlit application
├── requirements.txt       # Python dependencies
├── utils/
│   ├── detection.py      # Barcode & paper detection
│   ├── camera.py         # Camera management
│   └── pdfer.py          # PDF generation
└── README.md             # This file
```

### Adding Features

- Modify `utils/detection.py` for new detection algorithms
- Update `utils/pdfer.py` for PDF customization
- Extend `app.py` for UI enhancements

## 📄 License

This project is open source. Feel free to modify and distribute.

## 🤝 Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create feature branch
3. Test thoroughly
4. Submit pull request

## 📞 Support

For issues and questions:

- Check troubleshooting section
- Review logs in debug panel
- Ensure all dependencies installed correctly
