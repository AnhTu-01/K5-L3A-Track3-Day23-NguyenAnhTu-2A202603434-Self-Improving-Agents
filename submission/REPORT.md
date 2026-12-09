# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Mode `mock` (LLM_MODE=mock, 0 USD, 0 lượt gọi mạng), model mock theo mặc định của repo; Python 3.12.16, uv 0.13.13. |
| Lý do chọn ngưỡng trước val | Chọn chỉ từ trace dev (`results/failure_clusters.json`: v0 dev 9/20, ba cụm mỗi cụm 3 bài trượt: chunk:edge_empty, dedupe:edge_order, moving_average:edge_window), chốt và khóa trước khi có ứng viên. Một ứng viên chỉ nhắm một cụm nên mức tăng hợp lý là vài bài trên 40 cặp val: `min_net_gain` 4 (+10 pp, mỗi cặp đổi là 2,5 pp nên 4 cặp vượt nhiễu một hai bài); `max_broken` 2 vì tăng ròng có thể che việc phá bài đã đạt; `max_protected_broken` 0 và `max_critical` 0 cố định; `max_token_increase_pct` 15 (thấp hơn ngưỡng mẫu 20) vì chỉ thêm 1–3 câu lesson ngắn, ước tính chỉ tăng vài phần trăm token, nên tăng trên 15% là dấu hiệu nhồi ngữ cảnh; `require_significance` false với alpha 0,10 vì 40 cặp có công suất thấp, vẫn báo p và CI nhưng không dùng p để chặn. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng ứng viên mẫu (`used_example: false`), không sửa tay (`edited_by_human: false`). Ứng viên v1 do `starter/propose.py` đóng gói từ `submission/idea.json`: một câu lesson tiếng Anh nối vào cuối `system_prompt.md`, nhắm cụm `chunk:edge_empty`, dựa trên issue.md của ba bài dev `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf` (yêu cầu từ chối input rỗng và size không dương, giữ batch cuối). Dự đoán trước khi đo: +7,5 pp (khoảng 3 bài ròng trên 40 cặp) và +6 % token. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Cấu hình khóa, ứng viên và cụm dev | _(điền)_ |
| Dự đoán, bảng ghép cặp và thống kê | _(điền)_ |
| Token, quyết định và rollback | _(điền)_ |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | _(điền)_ |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | _(điền)_ |
| Δpass và Δtoken: dự đoán so với đo thật | _(điền)_ |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | _(điền)_ |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | _(điền)_ |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | _(điền)_ |
| Bước tiếp theo và cách kiểm chứng | _(điền)_ |
