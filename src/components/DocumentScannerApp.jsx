import React, { useEffect, useRef, useState, useMemo } from "react";

/**
 * React Document Scanner App
 * - Live edge detection overlay (OpenCV.js)
 * - Perspective correction for each capture
 * - First page barcode read from top-right region
 * - Multi-page capture & stitch to single PDF (pdf-lib)
 * - Default filename from barcode, with rename confirmation
 * - Session gallery + PDF preview
 *
 * ⚠️ Peer deps (install):
 *   npm i pdf-lib @zxing/browser @zxing/library
 *   # OpenCV.js is loaded via <script> for best perf (see README below)
 *
 * <script async src="https://docs.opencv.org/4.x/opencv.js" ></script>
 */

// Minimal inline styles for overlay
const overlayStyles = {
  box: {
    position: "absolute",
    inset: 0,
    pointerEvents: "none",
  },
  quad: {
    position: "absolute",
    border: "2px solid #22c55e",
    boxShadow: "0 0 0 9999px rgba(0,0,0,0.2)",
    transition: "all 120ms ease",
  },
  hud: {
    position: "absolute",
    bottom: 8,
    left: 8,
    background: "rgba(0,0,0,0.55)",
    color: "#fff",
    fontSize: 12,
    padding: "6px 8px",
    borderRadius: 8,
  },
};

// Utility: wait for OpenCV global (cv)
function useOpenCVReady() {
  const [ready, setReady] = useState(
    typeof window !== "undefined" && !!window.cv && !!window.cv.Mat
  );
  useEffect(() => {
    let t;
    const check = () => {
      if (window.cv && window.cv.Mat) setReady(true);
      else t = setTimeout(check, 150);
    };
    if (!ready) check();
    return () => clearTimeout(t);
  }, [ready]);
  return ready;
}

// ZXing helpers
import { BrowserMultiFormatReader, NotFoundException } from "@zxing/library";

const zxingReader = new BrowserMultiFormatReader();

async function detectBarcodeFromCanvas(canvas, { preferRegion } = {}) {
  // Try native BarcodeDetector first (Chrome/Edge/Safari ~recent), fallback to ZXing.
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  let region = null;
  if (preferRegion) {
    const { x, y, w, h } = preferRegion;
    const rCanvas = document.createElement("canvas");
    rCanvas.width = w;
    rCanvas.height = h;
    const rctx = rCanvas.getContext("2d");
    rctx.drawImage(canvas, x, y, w, h, 0, 0, w, h);
    region = rCanvas;
  }
  const target = region || canvas;

  if ("BarcodeDetector" in window) {
    try {
      const detector = new window.BarcodeDetector({
        formats: [
          "qr_code",
          "code_128",
          "code_39",
          "ean_13",
          "ean_8",
          "upc_a",
          "upc_e",
          "pdf417",
        ],
      });
      const bitmap = await createImageBitmap(target);
      const results = await detector.detect(bitmap);
      if (results && results[0]) return results[0].rawValue;
    } catch (e) {
      /* fall through to ZXing */
    }
  }
  try {
    // ZXing expects <video|img|canvas>. We'll pass the <canvas> directly.
    const res = await zxingReader.decodeFromImage(
      undefined,
      target.toDataURL("image/png")
    );
    return res?.getText?.() || res?.text || null;
  } catch (err) {
    if (!(err instanceof NotFoundException)) console.debug("ZXing error", err);
    return null;
  }
}

// Perspective-correct and enhance for OCR
function warpAndEnhance(srcMat, quad) {
  const cv = window.cv;
  const { width: W, height: H } = srcMat.size();

  // Order quad points TL, TR, BR, BL
  const order = (pts) => {
    // pts: [{x,y} * 4]
    const sum = pts.map((p) => p.x + p.y);
    const diff = pts.map((p) => p.y - p.x);
    const tl = pts[sum.indexOf(Math.min(...sum))];
    const br = pts[sum.indexOf(Math.max(...sum))];
    const tr = pts[diff.indexOf(Math.min(...diff))];
    const bl = pts[diff.indexOf(Math.max(...diff))];
    return [tl, tr, br, bl];
  };
  const [tl, tr, br, bl] = order(quad);

  // Target width/height (estimate as max of edges)
  const wA = Math.hypot(br.x - bl.x, br.y - bl.y);
  const wB = Math.hypot(tr.x - tl.x, tr.y - tl.y);
  const maxW = Math.max(wA, wB);
  const hA = Math.hypot(tr.x - br.x, tr.y - br.y);
  const hB = Math.hypot(tl.x - bl.x, tl.y - bl.y);
  const maxH = Math.max(hA, hB);
  const dstSize = new cv.Size(Math.round(maxW), Math.round(maxH));

  const srcTri = cv.matFromArray(4, 1, cv.CV_32FC2, [
    tl.x,
    tl.y,
    tr.x,
    tr.y,
    br.x,
    br.y,
    bl.x,
    bl.y,
  ]);
  const dstTri = cv.matFromArray(4, 1, cv.CV_32FC2, [
    0,
    0,
    dstSize.width - 1,
    0,
    dstSize.width - 1,
    dstSize.height - 1,
    0,
    dstSize.height - 1,
  ]);

  const M = cv.getPerspectiveTransform(srcTri, dstTri);
  const warped = new cv.Mat();
  cv.warpPerspective(
    srcMat,
    warped,
    M,
    dstSize,
    cv.INTER_LINEAR,
    cv.BORDER_REPLICATE
  );

  // Enhance: grayscale -> bilateral (denoise)
  const gray = new cv.Mat();
  cv.cvtColor(warped, gray, cv.COLOR_RGBA2GRAY);
  const den = new cv.Mat();
  cv.bilateralFilter(gray, den, 9, 75, 75);

  // Adaptive threshold (clean binary), then slight unsharp via Laplacian
  const thr = new cv.Mat();
  cv.adaptiveThreshold(
    den,
    thr,
    255,
    cv.ADAPTIVE_THRESH_GAUSSIAN_C,
    cv.THRESH_BINARY,
    27,
    15
  );

  // Merge to RGBA for PNG export
  const out = new cv.Mat();
  cv.cvtColor(thr, out, cv.COLOR_GRAY2RGBA);

  // Cleanup
  srcTri.delete();
  dstTri.delete();
  M.delete();
  warped.delete();
  gray.delete();
  den.delete();
  thr.delete();
  return out;
}

// Find largest 4-point contour (document)
function detectDocQuad(mat) {
  const cv = window.cv;
  const src = mat.clone();
  const gray = new cv.Mat();
  cv.cvtColor(src, gray, cv.COLOR_RGBA2GRAY);
  const blur = new cv.Mat();
  cv.GaussianBlur(gray, blur, new cv.Size(5, 5), 0);
  const edges = new cv.Mat();
  cv.Canny(blur, edges, 60, 160);
  const contours = new cv.MatVector();
  const hierarchy = new cv.Mat();
  cv.findContours(
    edges,
    contours,
    hierarchy,
    cv.RETR_LIST,
    cv.CHAIN_APPROX_SIMPLE
  );

  let best = null;
  let bestArea = 0;
  for (let i = 0; i < contours.size(); i++) {
    const cnt = contours.get(i);
    const peri = cv.arcLength(cnt, true);
    const approx = new cv.Mat();
    cv.approxPolyDP(cnt, approx, 0.02 * peri, true);
    if (approx.rows === 4) {
      const area = cv.contourArea(approx);
      if (area > bestArea) {
        bestArea = area;
        const pts = [];
        for (let j = 0; j < 4; j++) {
          const p = approx.intPtr(j, 0);
          pts.push({ x: p[0], y: p[1] });
        }
        best = pts;
      }
    }
    cnt.delete();
  }
  src.delete();
  gray.delete();
  blur.delete();
  edges.delete();
  contours.delete();
  hierarchy.delete();
  return best; // [{x,y}*4] | null
}

// PDF
import { PDFDocument, StandardFonts } from "pdf-lib";

async function pagesToPdf(pages, meta = {}) {
  const pdf = await PDFDocument.create();
  for (const p of pages) {
    const pngBytes = await fetch(p.dataUrl).then((r) => r.arrayBuffer());
    const png = await pdf.embedPng(pngBytes);
    // Scale to A4 portrait while keeping aspect
    const A4 = { w: 595.28, h: 841.89 };
    const page = pdf.addPage([A4.w, A4.h]);
    const { width, height } = png.size();
    const scale = Math.min((A4.w * 0.95) / width, (A4.h * 0.95) / height);
    const w = width * scale;
    const h = height * scale;
    page.drawImage(png, {
      x: (A4.w - w) / 2,
      y: (A4.h - h) / 2,
      width: w,
      height: h,
    });
  }
  if (meta.footer || meta.header) {
    const font = await pdf.embedFont(StandardFonts.Helvetica);
    pdf.getPages().forEach((page, idx) => {
      if (meta.header)
        page.drawText(meta.header, {
          x: 32,
          y: page.getHeight() - 28,
          size: 10,
          font,
          opacity: 0.6,
        });
      if (meta.footer)
        page.drawText(meta.footer.replace("{n}", String(idx + 1)), {
          x: 32,
          y: 18,
          size: 10,
          font,
          opacity: 0.6,
        });
    });
  }
  const bytes = await pdf.save();
  return new Blob([bytes], { type: "application/pdf" });
}

export default function DocumentScannerApp() {
  const videoRef = useRef(null);
  const overlayRef = useRef(null);
  const frameCanvasRef = useRef(null); // offscreen frame buffer
  const [streamOn, setStreamOn] = useState(false);
  const [pages, setPages] = useState([]); // {dataUrl, w,h}
  const [docQuad, setDocQuad] = useState(null);
  const [firstBarcode, setFirstBarcode] = useState(null);
  const [pdfUrl, setPdfUrl] = useState(null);
  const cvReady = useOpenCVReady();

  // Start camera
  useEffect(() => {
    (async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: "environment",
            width: { ideal: 1280 },
            height: { ideal: 720 },
          },
          audio: false,
        });
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play();
          setStreamOn(true);
        }
      } catch (e) {
        console.error("Camera error", e);
        alert(
          "Unable to access camera. Please allow permissions and use HTTPS."
        );
      }
    })();
    return () => {
      if (videoRef.current?.srcObject) {
        const tracks = videoRef.current.srcObject.getTracks();
        tracks.forEach((t) => t.stop());
      }
    };
  }, []);

  // Live edge detection loop (throttled)
  useEffect(() => {
    if (!streamOn || !cvReady) return;
    let rafId;
    const step = () => {
      const vid = videoRef.current;
      if (!vid || vid.readyState < 2) {
        rafId = requestAnimationFrame(step);
        return;
      }
      const cw = vid.videoWidth;
      const ch = vid.videoHeight;
      let can = frameCanvasRef.current;
      if (!can) {
        can = document.createElement("canvas");
        frameCanvasRef.current = can;
      }
      can.width = cw;
      can.height = ch;
      const ctx = can.getContext("2d");
      ctx.drawImage(vid, 0, 0, cw, ch);

      // OpenCV edge & quad
      try {
        const src = window.cv.imread(can);
        const quad = detectDocQuad(src);
        src.delete();
        setDocQuad(quad);
        drawOverlay(quad, cw, ch);
      } catch (e) {
        // silently ignore until cv is ready
      }
      rafId = requestAnimationFrame(step);
    };
    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  }, [streamOn, cvReady]);

  function drawOverlay(quad, cw, ch) {
    const el = overlayRef.current;
    if (!el) return;
    if (!quad) {
      el.style.outline = "2px dashed rgba(255,255,255,0.35)";
      el.innerHTML = "";
      return;
    }
    el.style.outline = "none";

    const minX = Math.min(...quad.map((p) => p.x));
    const maxX = Math.max(...quad.map((p) => p.x));
    const minY = Math.min(...quad.map((p) => p.y));
    const maxY = Math.max(...quad.map((p) => p.y));

    let box = el.querySelector(".quad-box");
    if (!box) {
      box = document.createElement("div");
      box.className = "quad-box";
      Object.assign(box.style, overlayStyles.quad);
      el.appendChild(box);
    }
    Object.assign(box.style, {
      left: `${minX}px`,
      top: `${minY}px`,
      width: `${maxX - minX}px`,
      height: `${maxY - minY}px`,
    });

    let hud = el.querySelector(".hud");
    if (!hud) {
      hud = document.createElement("div");
      hud.className = "hud";
      Object.assign(hud.style, overlayStyles.hud);
      el.appendChild(hud);
    }
    hud.textContent = "Align document within the box • Tap Capture";
  }

  async function handleCapture() {
    const vid = videoRef.current;
    if (!vid) return;
    const cw = vid.videoWidth;
    const ch = vid.videoHeight;
    const can = document.createElement("canvas");
    can.width = cw;
    can.height = ch;
    const ctx = can.getContext("2d");
    ctx.drawImage(vid, 0, 0, cw, ch);

    const src = window.cv.imread(can);
    let quad = docQuad;
    if (!quad)
      quad = detectDocQuad(src) || [
        { x: 0, y: 0 },
        { x: cw - 1, y: 0 },
        { x: cw - 1, y: ch - 1 },
        { x: 0, y: ch - 1 },
      ];

    const out = warpAndEnhance(src, quad); // Mat RGBA
    // Export to dataURL
    const outCanvas = document.createElement("canvas");
    outCanvas.width = out.size().width;
    outCanvas.height = out.size().height;
    window.cv.imshow(outCanvas, out);

    // If it's the first page, try to read BARCODE from top-right
    let barcode = firstBarcode;
    if (pages.length === 0) {
      const w = outCanvas.width,
        h = outCanvas.height;
      const region = {
        x: Math.floor(w * 0.62), // right 38%
        y: Math.floor(h * 0.02),
        w: Math.floor(w * 0.36),
        h: Math.floor(h * 0.22),
      };
      barcode = await detectBarcodeFromCanvas(outCanvas, {
        preferRegion: region,
      });
      if (barcode) setFirstBarcode(barcode);
    }

    const dataUrl = outCanvas.toDataURL("image/png", 1.0);
    setPages((prev) => [
      ...prev,
      { dataUrl, w: outCanvas.width, h: outCanvas.height },
    ]);

    // Cleanup
    src.delete();
    out.delete();
  }

  async function handleDone() {
    if (pages.length === 0) return;
    const suggested =
      firstBarcode || `scan-${new Date().toISOString().replace(/[:.]/g, "-")}`;
    const name =
      window.prompt("Use this filename? You can change it:", suggested) ||
      suggested;

    const blob = await pagesToPdf(pages, { footer: "Page {n}" });
    const pdfBlobUrl = URL.createObjectURL(blob);
    setPdfUrl(pdfBlobUrl);

    // Trigger file save
    const a = document.createElement("a");
    a.href = pdfBlobUrl;
    a.download = `${name}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function resetSession() {
    setPages([]);
    setFirstBarcode(null);
    if (pdfUrl) URL.revokeObjectURL(pdfUrl);
    setPdfUrl(null);
  }

  return (
    <div className="min-h-screen bg-neutral-900 text-white flex flex-col items-center p-4 gap-4">
      <h1 className="text-2xl font-semibold">Document Scanner</h1>

      <div className="relative w-full max-w-[720px] rounded-xl overflow-hidden bg-black">
        <video ref={videoRef} className="w-full h-auto" playsInline muted />
        <div ref={overlayRef} style={overlayStyles.box} />
      </div>

      <div className="flex gap-2">
        <button
          onClick={handleCapture}
          className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-600"
        >
          Capture
        </button>
        <button
          onClick={() => setPages([])}
          className="px-4 py-2 rounded-xl bg-zinc-700 hover:bg-zinc-600"
        >
          Clear Pages
        </button>
        <button
          onClick={handleDone}
          disabled={!pages.length}
          className="px-4 py-2 rounded-xl bg-blue-500 disabled:bg-blue-900/40 hover:bg-blue-600"
        >
          Done (Save PDF)
        </button>
        <button
          onClick={resetSession}
          className="px-4 py-2 rounded-xl bg-red-500 hover:bg-red-600"
        >
          New Session
        </button>
      </div>

      {!!firstBarcode && (
        <p className="text-emerald-300">
          Detected barcode (page 1): <b>{firstBarcode}</b>
        </p>
      )}

      {pages.length > 0 && (
        <div className="w-full max-w-[720px]">
          <h2 className="text-lg mb-2">
            Pages in this session ({pages.length})
          </h2>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
            {pages.map((p, i) => (
              <div key={i} className="bg-zinc-800 rounded-lg p-2">
                <img
                  src={p.dataUrl}
                  alt={`Page ${i + 1}`}
                  className="w-full h-auto rounded"
                />
                <div className="text-xs text-zinc-300 mt-1">Page {i + 1}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {pdfUrl && (
        <div className="w-full max-w-[720px] mt-4">
          <h3 className="mb-2">Saved PDF preview</h3>
          <iframe
            title="pdf-preview"
            src={pdfUrl}
            className="w-full h-[70vh] bg-white rounded"
          ></iframe>
        </div>
      )}

      <ReadmeBox />
    </div>
  );
}

function ReadmeBox() {
  return (
    <details className="w-full max-w-[720px] bg-zinc-800/60 rounded-xl p-4">
      <summary className="cursor-pointer text-sm text-zinc-200">
        Setup & Notes
      </summary>
      <div className="text-sm text-zinc-200 space-y-3 mt-3">
        <ol className="list-decimal pl-5 space-y-2">
          <li>
            Use over <b>HTTPS</b> (or <i>localhost</i>) for camera access.
          </li>
          <li>
            Install deps:{" "}
            <code>npm i pdf-lib @zxing/browser @zxing/library</code>
          </li>
          <li>
            Load OpenCV in <code>index.html</code>:
            <pre className="bg-black/40 p-2 rounded mt-1 whitespace-pre-wrap">{`<script async src="https://docs.opencv.org/4.x/opencv.js"></script>`}</pre>
          </li>
          <li>Place this component anywhere in your React app.</li>
          <li>
            On the first page, the app reads the <b>BARCODE</b> from the{" "}
            <b>top-right</b> region of the rectified image. Supported formats
            depend on your browser; we also fallback to ZXing.
          </li>
          <li>
            Images are enhanced for OCR: grayscale → bilateral denoise →
            adaptive threshold.
          </li>
        </ol>
        <p>
          Tip: Adjust the barcode region percentages inside{" "}
          <code>handleCapture()</code> if your layout differs.
        </p>
      </div>
    </details>
  );
}
