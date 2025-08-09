# Lộ trình triển khai & hiểu sâu **Video-RAG**

## 1) Kiến trúc tổng quan (map với sơ đồ)
- **Video Engine / Pixeltable**: demux audio & frames → ASR transcript, frame captions, image/text embeddings → lưu bảng đa phương thức.
- **MCP Server (tools)**: `similarity_search`, `extract_transcripts`, `extract_captions`, `get_frames`.
- **Agent API**: FastAPI + hàng đợi background + router chọn tool + LLM/VLM + streaming.
- **UI**: upload video, hỏi đáp, hiển thị transcript hits, khung hình, clip trích.

---

## 2) Lộ trình 6 giai đoạn (8–10 tuần, rút còn 3–4 tuần cho MVP)

### G0 — Chuẩn bị (1–2 ngày)
- Stack: Python, `ffmpeg` + PyAV/decord, **Pixeltable** (hoặc Qdrant/LanceDB), **faster-whisper** (ASR), **CLIP ViT-L/14** (image), **text-embedding-3-small** (text), một **VLM** (gpt-4o-mini/LLaVA/Qwen-VL).
- Khởi tạo repo: `ingest/`, `index/`, `retrieval/`, `agent/`, `ui/`, `ops/`.

### G1 — MVP “Speech-RAG” (Tuần 1)
- **Ingest audio**: chunk 20–30s, stride 5–10s; VAD nếu cần.
- **ASR** → `speech_index` (FAISS/HNSW).
- **Query**: embed câu hỏi → top-k transcript → hợp nhất cửa sổ ±5s.
- **LLM**: prompt *“chỉ dùng context được cung cấp”*.
- **KPI**: latency < 1.5s (retrieval), Recall@10 > 0.6.

### G2 — Thêm “Image/Caption-RAG” (Tuần 2–3)
- **Frame sampling**: 0.5–2 FPS; lưu `frame_idx, ts_ms`.
- **Caption** khung hình (mỗi N khung, N=8–16) → `caption_index`.
- **Image embeddings** (CLIP) → `image_index`.
- **Hybrid retrieval**: speech + caption + image → **RRF** (hoặc z-score sum) → **rerank** top-K bằng VLM/cross-encoder.

### G3 — Video Context Composer (Tuần 3–4)
- Gom hits theo **thời gian** (gap < 4–6s) thành **clip 10–25s**.
- Cắt clip (`ffmpeg`), tạo thumbnail, ghép transcript+caption đúng timestamp.
- Prompt *compose*: yêu cầu **trích dẫn timestamp** và **liệt kê khung hình minh chứng**.

### G4 — MCP Tools & Agent (Tuần 5–6)
- MCP:
  - `similarity_search(modality, query, k, t_from, t_to)`
  - `extract_transcripts(video_id, t_from, t_to)`
  - `extract_captions(video_id, t_from, t_to)`
  - `get_frames(video_id, t_from, t_to)`
- **Router**:
  - Câu hỏi “ai nói gì/bao nhiêu điểm/ở giây nào” → speech/caption.
  - Câu hỏi “màu, vị trí, đồ vật” → image/caption.
  - Mặc định hybrid.
- **API**: `/execute` (enqueue), `/status/{uuid}`, `/chat` (SSE) + log trace.

### G5 — Đánh giá & tối ưu (Tuần 7–8)
- **Tập test có nhãn**: (Q, GT timestamp) trên 10–15 video, 20–50 câu/video.
- **Metrics**  
  - Retrieval: Recall@k, MRR, nDCG, mAP (đúng theo giây).  
  - ASR: WER; Caption: CIDEr/BLEU + chấm tay.  
  - Cuối: **Answer accuracy** + **faithfulness** (trích dẫn đúng).
- **Hiệu năng/chi phí**: cache theo content-hash; HNSW `M=32, efSearch=128`; sampling 1 FPS cho nội dung năng động, 0.5 FPS talk show.

---

## 3) Thiết kế dữ liệu & chỉ mục

```text
video(id, path, duration_ms, meta{title,tags})
speech_chunks(id, video_id, start_ms, end_ms, text, text_emb)
frames(id, video_id, ts_ms, img_path, img_emb)
captions(id, video_id, start_ms, end_ms, text, text_emb)

Indexes:
- speech_index  (cosine/HNSW)
- caption_index (cosine/HNSW)
- image_index   (cosine/HNSW)

Storage cache:
- clips/ (mp4 theo [video_id, start_ms, end_ms])
- thumbs/
- contexts/ (JSON context đã compose)
```

---

## 4) Truy hồi & hợp nhất (cốt lõi)

1. **Lexical ⊕ Semantic**: BM25 trên transcript + embedding; chuẩn hoá điểm rồi cộng.  
2. **Đa mô thức**: chạy song song 3 truy hồi → **RRF**: `score = Σ 1/(k + rank_i)`.  
3. **Rerank**: VLM/LLM kiểm tra “đoạn này trả lời được không?” cho top-K.  
4. **Composer**: gom theo thời gian, xuất `evidence list` (timestamps + frame ids) → LLM trả lời.

---

## 5) Prompt & UX

**System prompt (rút gọn):**
```
You must answer only from provided video contexts.
Cite timestamps like [mm:ss–mm:ss]. If unsure, say you don't know.
Return a short answer, then evidence frames/timestamps.
```

**Tool-aware instructions:** khi nào dùng `search_transcripts` vs `get_frames`.

**UI**: tab *Search transcripts*, *Search captions*, *Images view*, *Get video context* + lịch sử chat.

---

## 6) Script xương sống

- `ingest_video.py`: demux → ASR → frames → caption → embeddings → upsert indexes.  
- `search.py`: nhận query → hybrid retrieval → compose context → in danh sách clip + timestamps.  
- `agent_api.py`: FastAPI endpoints + streaming SSE.  
- `notebooks/eval.ipynb`: Recall@k, nDCG, WER, ablation.

---

## 7) Tối ưu & vận hành

- Batching embeddings 256–512; async I/O.  
- Cold/Warm store: index + metadata trên SSD; clip cache local/NAS.  
- Multi-GPU cho caption nội bộ (hàng đợi job theo model).  
- Quyền riêng tư: blur mặt/biển số; TTL cho video tạm.

---

## 8) Bài tập “hiểu sâu”

- Viết lại **fusion** (RRF, Borda, weighted z-score) và so sánh.  
- Cross-encoder (CLIP-score) để **rerank**.  
- **Temporal grounding**: mini-model dự đoán đoạn thời gian từ query.  
- **Query routing** bằng classifier nhẹ (RoBERTa) thay rule-based.

---

## 9) Checklist bàn giao

- [ ] Ingest + 3 index (speech/caption/image)  
- [ ] Hybrid retrieval + RRF + rerank  
- [ ] Compose context + cắt clip + thumbnail  
- [ ] Agent API (execute/status/chat) + streaming  
- [ ] UI hiển thị hits + frames + clip preview  
- [ ] Bộ eval + trace Opik + báo cáo ablation
