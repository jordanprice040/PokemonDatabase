# The photo reader

What the Scan page uses to read print on a photo, on the person's own device. `../reader.js` runs it. About 30 MB on disk; a browser downloads it the first time someone scans, and then keeps it.

| File | What it is | From |
|---|---|---|
| `ort.wasm.min.js`, `ort-wasm-simd-threaded.mjs`, `ort-wasm-simd-threaded.wasm` | ONNX Runtime Web 1.31.1, which runs the models | npm `onnxruntime-web`, MIT |
| `find.onnx` | PP-OCRv6 tiny detection: where there is print | huggingface.co/PaddlePaddle/PP-OCRv6_tiny_det_onnx, Apache 2.0, unchanged |
| `read.onnx` | PP-OCRv6 small recognition: what it says, in English and Japanese | huggingface.co/PaddlePaddle/PP-OCRv6_small_rec_onnx, Apache 2.0, made smaller as below |
| `letters.txt` | The letters `read.onnx` knows, one a line, from that model's `inference.yml` | the same |

`read.onnx` was made from the published model (21.2 MB) with onnxruntime's `quantize_dynamic(..., op_types_to_quantize=["MatMul"], weight_type=QuantType.QUInt8)`, which takes it to 13.7 MB. On 39 private photos it read nearly the same as the original. Squeezing the convolutions too gives 5.5 MB but loses the last letter of many Japanese names. The tiny recognition model has no Japanese kana.

`LICENSE-onnxruntime.txt` and `LICENSE-paddleocr.txt` must stay beside the files and go out with the website.
