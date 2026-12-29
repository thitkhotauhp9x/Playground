# 24 Game với Hybrid Tree of Thoughts + DSPy

> Tài liệu và chú thích trong mã nguồn được viết bằng tiếng Việt đơn giản. Hãy đọc từ trên xuống nếu bạn mới làm quen với lập trình.

## 1. Trò chơi đang yêu cầu điều gì?

Bạn có bốn số, ví dụ:

    3, 3, 8, 8

Hãy dùng cả bốn số, mỗi số đúng một lần, kết hợp các phép cộng (+), trừ (-), nhân (*), chia (/) và dấu ngoặc để tạo ra kết quả 24.

Một lời giải cho ví dụ trên là:

    8 / (3 - 8 / 3) = 24

Chương trình phải tự tìm lời giải, không được đoán rồi nói rằng đáp án đúng.

## 2. Ý tưởng: giải như đi tìm đường trong mê cung

Hãy tưởng tượng mỗi tình trạng của trò chơi là một ngã tư trong mê cung:

- **State (tình trạng):** những số/thẻ phép tính còn lại trên bàn.
- **Thought (bước suy nghĩ):** ta vừa ghép hai thẻ bằng phép toán nào.
- **Node (ô/nút):** một vị trí trong cây tìm kiếm, lưu tình trạng và đường đã đi.
- **Generator (bộ tạo bước đi):** liệt kê các lối có thể thử tiếp.
- **Evaluator (bộ chấm điểm):** gợi ý nên thử lối nào trước.
- **Validator (trọng tài):** kiểm tra lời giải có thật sự đúng không.
- **DFS:** đi sâu theo một lối trước; nếu không được thì quay lại thử lối khác.

## 3. Ba bộ phận quan trọng nhất

1. **Generator** tạo ra các nước đi hợp lệ. Trong Game24, nó thử từng cặp số và các phép toán.
2. **Evaluator** xếp thứ tự các nước đi. DSPy có thể đóng vai người gợi ý này. Điểm cao chỉ có nghĩa là “hãy thử trước”, không có nghĩa là “đáp án đúng”.
3. **Validator** tự tính lại kết quả bằng Python và kiểm tra đủ bốn số, mỗi số đúng một lần. Đây mới là trọng tài quyết định đúng/sai.

Nếu không bật DSPy, chương trình dùng NeutralEvaluator: mọi lựa chọn có cùng điểm. Như vậy ta vẫn chạy được trò chơi mà không cần API key.

## 4. Đọc mã nguồn theo thứ tự

| File | Nhiệm vụ | Hãy hình dung |
|---|---|---|
| `src/tree_of_thoughts/models.py` | Định nghĩa các loại dữ liệu dùng chung | Những chiếc hộp có nhãn |
| `src/tree_of_thoughts/search.py` | Điều khiển việc thử các nhánh DFS | Người đi tìm đường trong mê cung |
| `examples/game24/domain.py` | Luật chơi, phép tính, tạo bước đi và trọng tài | Bộ luật và bộ thẻ của trò chơi |
| `examples/game24/dspy_evaluator.py` | Hỏi AI để xếp thứ tự nhánh | Người gợi ý |
| `examples/game24/solver.py` | Nối các bộ phận và chạy chương trình | Người điều phối |
| `tests/` | Kiểm tra các bộ phận có hoạt động đúng không | Các câu hỏi kiểm tra |

Mỗi hàm trong các file Python trên có chú thích tiếng Việt ngay phía trên để giải thích nó làm gì.

## 5. Vì sao phải dùng Fraction?

Nếu máy tính đổi 1/3 thành số thập phân thì có thể chỉ lưu một số gần đúng như 0.333333... Khi làm nhiều phép tính, sai số nhỏ có thể tích tụ.

`Fraction` giữ nguyên phân số 1/3. Vì thế chương trình có thể kiểm tra chính xác kết quả có bằng 24 hay không, thay vì so sánh những số thập phân gần giống nhau.

## 6. Chạy chương trình

Từ thư mục gốc repository:

    poetry run python -m examples.game24.solver 3 3 8 8

Bật DSPy (cần cấu hình thông tin xác thực cho mô hình):

    poetry run python -m examples.game24.solver 3 3 8 8 --dspy-model openai/gpt-4o-mini

Giới hạn số ô mà chương trình được phép tạo:

    poetry run python -m examples.game24.solver 3 3 8 8 --max-nodes 5000

## 7. Chạy bài kiểm tra

    poetry run pytest tests/test_game24.py tests/test_tree_of_thoughts_search.py

Các bài kiểm tra cố tình tạo ra những tình huống sai, ví dụ dùng thừa số 8 hoặc kết quả không bằng 24. Nếu trọng tài từ chối các trường hợp đó thì chương trình đang bảo vệ luật chơi.

## 8. Phạm vi hiện tại và phần chưa làm

- Đã có DFS; chưa có BFS, Beam Search và Best-First Search.
- Chưa có Revision, Recovery, checkpoint/resume hoặc lưu cây tìm kiếm ra cơ sở dữ liệu.
- DSPy mới là bộ chấm điểm tùy chọn; chưa có số liệu so sánh hiệu quả với baseline.
- Nếu chạm giới hạn số nút hoặc độ sâu, chương trình có thể dừng trước khi thử hết mọi khả năng.
