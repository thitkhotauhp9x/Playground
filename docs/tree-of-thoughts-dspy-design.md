# Thiết kế Tree of Thoughts với DSPy

> Trạng thái: Tài liệu thiết kế — chưa triển khai framework.
>
> Phạm vi: Xây dựng một framework Tree of Thoughts (ToT) tổng quát, dùng DSPy làm lớp tương tác với mô hình ngôn ngữ.

## 1. Mục tiêu

Tree of Thoughts mở rộng cách suy luận tuyến tính (Chain of Thought) bằng cách cho phép mô hình:

1. Sinh nhiều hướng suy luận tại một trạng thái.
2. Đánh giá mức độ triển vọng của từng trạng thái.
3. Chọn trạng thái để tiếp tục mở rộng.
4. Dừng khi tìm được lời giải, đạt điều kiện kết thúc hoặc hết ngân sách tìm kiếm.

Mục tiêu của tài liệu là xác định kiến trúc, giao diện thành phần, chiến lược tìm kiếm và tiêu chí nghiệm thu trước khi triển khai mã nguồn.

### 1.1. Mục tiêu cụ thể

- Dùng DSPy để định nghĩa và tối ưu các mô-đun sinh Thought và đánh giá State.
- Tách thuật toán tìm kiếm khỏi DSPy và khỏi nhà cung cấp LLM.
- Biểu diễn rõ ràng cây tìm kiếm: Node, State, Thought và quan hệ cha–con.
- Hỗ trợ nhiều chiến lược tìm kiếm, không khóa framework vào một biến thể BFS.
- Cho phép xác minh lời giải bằng validator độc lập với đánh giá của LLM.
- Theo dõi lịch sử, số lần gọi LLM, thời gian và ngân sách.

### 1.2. Ngoài phạm vi

- Không tích hợp hoặc phụ thuộc vào Grapheme–Phoneme Mapping.
- Không sử dụng SAT/Z3 làm thành phần cốt lõi.
- Không giả định một miền bài toán cụ thể.
- Không xem điểm số do LLM tạo ra là bằng chứng chắc chắn rằng lời giải đúng.

## 2. Khái niệm và thuật ngữ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Problem | Bài toán cần giải |
| Thought | Một ý tưởng hoặc bước suy luận có thể mở rộng |
| State | Trạng thái hiện tại sau một hoặc nhiều Thought |
| Node | Nút trong cây tìm kiếm, chứa State và metadata |
| Parent / Child | Quan hệ giữa trạng thái trước và trạng thái được mở rộng |
| Generator | Thành phần sinh các Thought tiếp theo |
| Evaluator | Thành phần ước lượng mức độ triển vọng của State |
| Validator | Thành phần kiểm chứng một lời giải theo quy tắc độc lập |
| Search Strategy | Thuật toán quyết định nút nào được mở rộng tiếp theo |

**Phân biệt Thought và State:** Thought là phần suy luận mới được đề xuất; State là ngữ cảnh tích lũy sau khi áp dụng Thought đó. Một Node đại diện cho một State trong cây tìm kiếm.

## 3. Quy trình tổng quát

```mermaid
flowchart TD
    A[Problem] --> B[Initial State]
    B --> C[Select Node]
    C --> D[Generate Thoughts]
    D --> E[Create Child States]
    E --> F[Evaluate States]
    F --> G{Validator confirms solution?}
    G -->|Yes| H[Return Solution]
    G -->|No| I[Update Search Frontier]
    I --> J{Stop condition reached?}
    J -->|No| C
    J -->|Yes| K[Return Best Candidate / Failure]
```

Quy trình tìm kiếm được điều khiển bởi Search Strategy. Generator và Evaluator có thể được hiện thực bằng DSPy, nhưng Search Engine không được phụ thuộc trực tiếp vào API cụ thể của DSPy.

## 4. Kiến trúc đề xuất

```text
Problem
  |
  v
Tree of Thoughts Orchestrator
  |
  +-- Search Strategy
  |     +-- Breadth-First Search
  |     +-- Depth-First Search
  |     +-- Beam Search
  |     +-- Best-First Search
  |
  +-- Thought Generator (interface)
  |     +-- DSPy Generator
  |
  +-- State Evaluator (interface)
  |     +-- DSPy Evaluator
  |
  +-- Solution Validator (interface)
  |
  +-- Search Tree / State Store
  |
  +-- Observability
        +-- Search History
        +-- Metrics and Budget
```

### 4.1. Các lớp trách nhiệm

| Lớp | Trách nhiệm | Không nên đảm nhiệm |
|---|---|---|
| Core | Định nghĩa Problem, Thought, State, Node và Tree | Gọi LLM |
| DSPy Modules | Sinh Thought, đánh giá State qua DSPy | Điều khiển vòng tìm kiếm |
| Search | Chọn nút, mở rộng, cắt tỉa và kết thúc | Phụ thuộc vào prompt cụ thể |
| Validation | Kiểm chứng điều kiện lời giải | Chấm điểm độ triển vọng |
| Observability | Ghi log, thống kê và ngân sách | Thay đổi nội dung State |

### 4.2. Nguyên tắc phụ thuộc

- Search Engine chỉ làm việc với các interface Generator, Evaluator và Validator.
- DSPy là một adapter triển khai các interface đó.
- Core không import DSPy.
- Có thể thay DSPy bằng một adapter khác mà không cần viết lại thuật toán tìm kiếm.
- Validator có quyền xác nhận hoặc từ chối lời giải; Evaluator chỉ cung cấp ước lượng để định hướng tìm kiếm.

## 5. Thiết kế thành phần

### 5.1. Thought Generator

Đầu vào:

- Problem.
- State hiện tại.
- Số bước còn lại hoặc giới hạn sinh.
- Các ràng buộc và ngữ cảnh liên quan.

Đầu ra: danh sách Thought độc lập, có thể mở rộng thành các State con.

Yêu cầu:

- Sinh nhiều lựa chọn có ý nghĩa khác nhau.
- Không lặp lại Thought đã có trong cùng State.
- Không tự tuyên bố lời giải là hợp lệ.
- Hỗ trợ giới hạn số lượng candidates.

### 5.2. State Evaluator

Đầu vào:

- Problem.
- State cần đánh giá.
- Tiêu chí đánh giá.

Đầu ra đề xuất:

- Score: điểm triển vọng trong một thang đo được cấu hình.
- Rationale: lý do ngắn gọn.
- Status: trạng thái ước lượng như promising, uncertain hoặc dead-end.
- Is-complete: tín hiệu cho biết mô hình cho rằng State đã hoàn chỉnh.

Score là heuristic, không phải xác suất đúng và không thay thế Validator.

### 5.3. Solution Validator

Validator có thể là:

- Hàm Python xác định.
- Bộ luật nghiệp vụ.
- Bộ kiểm thử.
- Bộ giải hoặc công cụ chuyên biệt của bài toán.
- Một validator từ xa, nếu có cơ chế kiểm soát độ tin cậy.

Giao diện cần độc lập với DSPy. Kết quả nên phân biệt ít nhất: valid, invalid và inconclusive. Nếu không có Validator, framework phải ghi rõ rằng kết quả chỉ được LLM tự đánh giá, chưa được xác minh độc lập.

### 5.4. Search Tree

Mỗi Node nên lưu:

- ID duy nhất.
- Parent ID.
- Child IDs.
- State.
- Thought vừa tạo ra Node này.
- Depth.
- Score và rationale.
- Trạng thái validation.
- Trạng thái mở rộng (chưa mở rộng, đang mở rộng, đã mở rộng, bị cắt tỉa).
- Metadata và dấu thời gian cần thiết.

Không nên chỉ lưu một chuỗi Thought nối tiếp nếu mục tiêu là hỗ trợ nhiều chiến lược tìm kiếm và truy vết cây.

## 6. Chiến lược tìm kiếm

| Chiến lược | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| BFS | Mở rộng lần lượt theo từng độ sâu | Bao phủ các tầng tìm kiếm | Có thể bùng nổ số Node |
| DFS | Đi sâu theo một nhánh trước | Bộ nhớ thấp hơn trong một số trường hợp | Có thể đi sâu vào nhánh kém |
| Beam Search | Mỗi tầng chỉ giữ lại k Node tốt nhất | Kiểm soát độ rộng và chi phí | Có thể loại bỏ nhánh chứa lời giải |
| Best-First Search | Ưu tiên Node có heuristic tốt nhất | Linh hoạt theo điểm đánh giá | Có thể thiên lệch theo heuristic |

**Lưu ý về thuật toán tham chiếu:** Mã Tree of Thoughts của Princeton có triển khai BFS theo từng tầng và giới hạn số trạng thái được chọn ở mỗi tầng thông qua tham số chọn mẫu. Khi có giới hạn này, hành vi thực tế gần với Beam Search hơn BFS vét cạn. Tài liệu và API của framework cần phân biệt rõ hai chế độ.

### 6.1. Vòng lặp tìm kiếm

1. Khởi tạo Root Node từ Problem.
2. Search Strategy chọn Node cần mở rộng.
3. Generator sinh các Thought candidates.
4. Core tạo Child Nodes tương ứng.
5. Loại bỏ candidates trùng lặp theo chính sách deduplication.
6. Evaluator chấm điểm các State.
7. Validator kiểm tra các State có khả năng là lời giải.
8. Search Strategy cập nhật frontier và quyết định bước tiếp theo.
9. Kết thúc khi tìm được lời giải hợp lệ hoặc đạt điều kiện dừng.

### 6.2. Điều kiện dừng

- Tìm thấy lời giải được Validator xác nhận.
- Đạt độ sâu tối đa.
- Đạt giới hạn số Node.
- Đạt ngân sách số lần gọi LLM hoặc token.
- Hết thời gian thực thi.
- Không còn Node có thể mở rộng.

Khi hết ngân sách mà chưa xác minh được lời giải, kết quả phải được đánh dấu là chưa tìm thấy lời giải đã xác minh, không được tự động coi candidate tốt nhất là lời giải đúng.

## 7. Thiết kế DSPy

DSPy chịu trách nhiệm định nghĩa các tác vụ ngôn ngữ dưới dạng Signature và Module.

Các Signature dự kiến:

| Signature | Input | Output |
|---|---|---|
| GenerateThoughts | Problem, State, constraints | Thought candidates |
| EvaluateState | Problem, State, evaluation criteria | Score, rationale, status |
| RefineThoughts (tùy chọn) | Problem, State, feedback | Revised candidates |

Nguyên tắc triển khai:

- Ưu tiên output có cấu trúc thay vì yêu cầu mô hình trả về văn bản tự do rồi tách dòng.
- Ràng buộc kiểu dữ liệu và kiểm tra output trước khi đưa vào Search Engine.
- Prompt/Signature phải có thể thay thế và tối ưu độc lập.
- Cấu hình LM, temperature và giới hạn output ở lớp cấu hình.
- Không đặt API key trong mã nguồn hoặc tài liệu.
- Có thể dùng DSPy optimizer ở giai đoạn sau, khi đã có tập dữ liệu và metric đánh giá đáng tin cậy.

## 8. Cấu trúc package dự kiến

Đây là cấu trúc mục tiêu, chưa phải cấu trúc mã nguồn đã được tạo:

```text
src/app/libs/tree_of_thoughts/
├── __init__.py
├── core/
│   ├── problem.py
│   ├── thought.py
│   ├── state.py
│   ├── node.py
│   └── tree.py
├── interfaces/
│   ├── generator.py
│   ├── evaluator.py
│   ├── validator.py
│   └── strategy.py
├── dspy/
│   ├── signatures.py
│   ├── generator.py
│   └── evaluator.py
├── search/
│   ├── bfs.py
│   ├── dfs.py
│   ├── beam_search.py
│   └── best_first.py
├── observability/
│   ├── history.py
│   └── metrics.py
└── config.py

tests/
└── app/
    └── libs/
        └── tree_of_thoughts/
```

## 9. Cấu hình tìm kiếm

Ví dụ cấu hình khái niệm:

```python
SearchConfig(
    strategy="beam",
    beam_width=3,
    branching_factor=4,
    max_depth=5,
    max_nodes=100,
    max_llm_calls=300,
    timeout_seconds=120,
)
```

Các giá trị trên chỉ là ví dụ để minh họa cấu hình, không phải benchmark hoặc mặc định đã được kiểm chứng.

Framework cần kiểm tra cấu hình trước khi chạy, đồng thời ghi nhận lý do kết thúc khi bất kỳ giới hạn nào được kích hoạt.

## 10. Kiểm thử và tiêu chí nghiệm thu

### 10.1. Unit tests

- Tạo Node, liên kết Parent/Child và tính Depth.
- Sinh và thêm Child Nodes đúng cấu trúc.
- Deduplication không loại nhầm các State khác nhau.
- BFS duyệt đúng thứ tự theo tầng.
- DFS duyệt đúng thứ tự theo nhánh.
- Beam Search giữ đúng số Node theo cấu hình.
- Best-First Search chọn Node theo heuristic.
- Validator phân biệt valid, invalid và inconclusive.
- Điều kiện dừng và ngân sách được thực thi chính xác.

### 10.2. Integration tests

- DSPy Generator trả về candidates đúng schema.
- DSPy Evaluator trả về kết quả hợp lệ.
- Search Engine hoạt động với mock Generator/Evaluator mà không cần API key.
- Có thể thay DSPy adapter bằng adapter giả lập mà không thay đổi Search Engine.
- Lỗi từ LLM được xử lý và ghi nhận, không làm sai lệch trạng thái cây.

### 10.3. KPI nghiệm thu

| KPI | Mục tiêu | Bằng chứng |
|---|---|---|
| Tách lớp | Core và Search không import DSPy | Kiểm tra dependency/import |
| Chiến lược | BFS và Beam Search vượt qua bộ unit test | Kết quả pytest |
| Tính đúng đắn | Validator được gọi trước khi công nhận lời giải | Unit/integration tests |
| Truy vết | Mỗi Node có thể truy ngược Parent và lịch sử | Tree/history tests |
| Ngân sách | Giới hạn Node, LLM calls và timeout được thực thi | Budget tests |

## 11. Lộ trình triển khai

### Phase 1 — Core và thuật toán tham chiếu

- Định nghĩa Problem, Thought, State, Node và Search Tree.
- Xây dựng Generator/Evaluator/Validator interfaces.
- Triển khai BFS và Beam Search.
- Viết unit tests với mock components.

**Điều kiện hoàn thành:** Search Engine chạy được mà không cần DSPy hoặc API key.

### Phase 2 — DSPy adapters

- Xây dựng Signatures.
- Xây dựng Thought Generator và State Evaluator.
- Kiểm tra schema, lỗi đầu ra và retry policy.
- Chạy integration tests với LM được cấu hình.

**Điều kiện hoàn thành:** DSPy có thể thay thế mock components mà không sửa Search Engine.

### Phase 3 — Mở rộng và quan sát

- Bổ sung DFS và Best-First Search.
- Bổ sung history, metrics và ngân sách.
- Thêm deduplication policy và kiểm thử hiệu năng.
- Đánh giá chất lượng trên các bài toán mẫu độc lập.

**Điều kiện hoàn thành:** Có thể so sánh các chiến lược trên cùng một tập bài toán và cùng giới hạn ngân sách.

## 12. Quyết định thiết kế cần giữ nhất quán

1. Thought, State và Node là ba khái niệm riêng biệt.
2. Search Engine không phụ thuộc DSPy.
3. Evaluator chỉ định hướng tìm kiếm; Validator mới xác minh lời giải.
4. BFS vét cạn và Beam Search có cắt tỉa phải là hai chế độ phân biệt.
5. Mọi giới hạn tìm kiếm phải quan sát và kiểm thử được.
6. Framework không phụ thuộc vào một bài toán hoặc một nhà cung cấp LLM cụ thể.

## 13. Tài liệu tham khảo

- Yao, S., Yu, D., Zhao, J., Shafran, I., Griffiths, T., Cao, Y., & Narasimhan, K. (2023). *Tree of Thoughts: Deliberate problem solving with large language models*. arXiv. https://arxiv.org/abs/2305.10601
- Princeton NLP. (n.d.). *Tree of Thoughts implementation*. GitHub. https://github.com/princeton-nlp/tree-of-thought-llm
- DSPy. (n.d.). *DSPy documentation*. https://dspy.ai/
