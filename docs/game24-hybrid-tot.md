# 24 Game với Hybrid Tree of Thoughts + DSPy

## Phạm vi

Đây là ứng dụng benchmark cho framework Tree of Thoughts tổng quát. Package tree_of_thoughts không phụ thuộc 24 Game, DSPy hoặc bất kỳ bài toán miền cụ thể nào. Ứng dụng 24 Game nằm trong thư mục examples/game24.

## Quy tắc

- Đầu vào gồm đúng bốn số nguyên.
- Mỗi số phải được sử dụng đúng một lần.
- Chỉ dùng các phép cộng, trừ, nhân, chia và dấu ngoặc.
- Kết quả phải bằng chính xác 24.
- Phân số được tính bằng fractions.Fraction; không dùng float để xác nhận kết quả.

## Kiến trúc Hybrid

1. Game24Generator tạo trạng thái kế tiếp bằng phép toán chính xác.
2. DepthFirstSearch điều khiển cây tìm kiếm, thứ tự DFS và giới hạn tài nguyên.
3. DSPyStateEvaluator (tùy chọn) chấm điểm heuristic cho trạng thái. Điểm chỉ dùng để sắp xếp thứ tự mở rộng.
4. Game24Validator độc lập đánh giá cây biểu thức, kiểm tra đủ bốn lá đầu vào và xác nhận kết quả bằng 24.
5. Khi không cấu hình DSPy, NeutralEvaluator cung cấp baseline xác định, không cần API key.

LLM không sinh phép toán, không thực hiện phép tính và không có quyền xác nhận lời giải. Điều này giúp benchmark tách biệt hiệu quả của heuristic khỏi tính đúng đắn toán học.

## Chạy

Từ thư mục gốc repository:

    poetry run python -m examples.game24.solver 3 3 8 8

Bật DSPy (cần cấu hình thông tin xác thực cho LM theo môi trường):

    poetry run python -m examples.game24.solver 3 3 8 8 --dspy-model openai/gpt-4o-mini

Giới hạn số node:

    poetry run python -m examples.game24.solver 3 3 8 8 --max-nodes 5000

## Kiểm thử

    poetry run pytest tests/test_game24.py tests/test_tree_of_thoughts_search.py

## Giới hạn của phiên bản đầu

- Mới hiện thực DFS; BFS, Beam Search và Best-First Search là các chiến lược tiếp theo.
- Chưa có Revision, Recovery, checkpoint/resume hoặc persistence.
- DSPy evaluator là heuristic tùy chọn; kết quả có thể không ổn định giữa các lần gọi mô hình.
- Tính đầy đủ của DFS chỉ được bảo đảm khi không chạm giới hạn node/depth và generator duyệt đầy đủ các phép toán hợp lệ.
