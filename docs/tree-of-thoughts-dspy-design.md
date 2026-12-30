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
- Trạng thái nhánh: active, suspended, pruned, failed hoặc solved.
- Lý do nhánh bị dừng, bị cắt tỉa hoặc được khôi phục.
- Phiên bản State và tham chiếu đến checkpoint gần nhất (nếu có).
- Số lần Revision và Recovery đã thực hiện.

Không nên chỉ lưu một chuỗi Thought nối tiếp nếu mục tiêu là hỗ trợ nhiều chiến lược tìm kiếm và truy vết cây. Cần giữ phân biệt giữa Node đã bị loại khỏi frontier và Node đã bị xóa: loại khỏi frontier không đồng nghĩa với xóa dữ liệu hoặc mất khả năng khôi phục.

## 6. Chiến lược tìm kiếm

| Chiến lược | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| BFS | Mở rộng lần lượt theo từng độ sâu | Bao phủ các tầng tìm kiếm | Có thể bùng nổ số Node |
| DFS | Đi sâu theo một nhánh trước | Bộ nhớ thấp hơn trong một số trường hợp | Có thể đi sâu vào nhánh kém |
| Beam Search | Mỗi tầng chỉ giữ lại k Node tốt nhất | Kiểm soát độ rộng và chi phí | Có thể loại bỏ nhánh chứa lời giải |
| Best-First Search | Ưu tiên Node có heuristic tốt nhất | Linh hoạt theo điểm đánh giá | Có thể thiên lệch theo heuristic |

**Lưu ý về thuật toán tham chiếu:** Mã Tree of Thoughts của Princeton có triển khai BFS theo từng tầng và giới hạn số trạng thái được chọn ở mỗi tầng thông qua tham số chọn mẫu. Khi có giới hạn này, hành vi thực tế gần với Beam Search hơn BFS vét cạn. Tài liệu và API của framework cần phân biệt rõ hai chế độ.

**Tài liệu giải thích DFS:** Xem [Depth-First Search (DFS) trong Tree of Thoughts](tree-of-thoughts-dfs.md) để tìm hiểu Stack/LIFO, thứ tự mở rộng nhánh, Backtracking, vai trò của Generator/Evaluator/Validator, độ phức tạp, giới hạn và checklist kiểm thử.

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

## 6.3. Ba cơ chế phục hồi: Backtracking, Revision và Recovery

Framework cần hỗ trợ cả ba cơ chế, nhưng phải xem chúng là ba thao tác khác nhau. Không gộp tất cả vào một hàm `backtrack()`.

| Cơ chế | Mục đích | Thao tác chính | Có tạo State mới không? |
|---|---|---|---|
| Backtracking | Rời nhánh hiện tại để thử một lựa chọn khác | Chuyển quyền tìm kiếm về một Node tổ tiên hoặc điểm phân nhánh còn lựa chọn chưa thử | Không nhất thiết |
| Revision | Sửa hướng suy luận hoặc State dựa trên feedback | Gọi Revision Module để đề xuất một Thought/State thay thế | Có; phải tạo phiên bản hoặc Node mới |
| Recovery | Khôi phục nhánh đã tạm dừng hoặc checkpoint để tiếp tục | Đưa Node/nhánh đủ điều kiện trở lại frontier hoặc nạp checkpoint | Không nhất thiết |

### 6.3.1. Backtracking — quay lui qua nhánh khác

Backtracking được kích hoạt khi nhánh hiện tại:

- Được Validator xác nhận là invalid.
- Bị đánh giá là dead-end và chính sách tìm kiếm cho phép loại bỏ.
- Không thể mở rộng thêm.
- Vượt giới hạn riêng của nhánh (ví dụ độ sâu hoặc số lần thử).
- Bị người điều phối tìm kiếm yêu cầu chuyển sang nhánh khác.

Quy trình:

1. Đánh dấu Node hiện tại hoặc nhánh hiện tại là failed hoặc exhausted, kèm nguyên nhân.
2. Đi ngược quan hệ Parent để tìm điểm phân nhánh gần nhất còn Child chưa được thử.
3. Chọn Child tiếp theo theo thứ tự hoặc chính sách của Search Strategy.
4. Tiếp tục mở rộng từ Child đó.
5. Nếu không còn lựa chọn, tiếp tục quay lui lên tổ tiên.
6. Nếu toàn bộ cây không còn nhánh khả dụng, kết thúc với trạng thái exhausted.

Backtracking không được xóa Node hoặc sửa lịch sử đã ghi. Nó chỉ thay đổi vị trí/ưu tiên tìm kiếm. Thứ tự thử nhánh phải xác định được để có thể tái hiện quá trình.

### 6.3.2. Revision — yêu cầu mô hình sửa hướng suy luận

Revision dùng khi nhánh có thể cứu vãn bằng cách sửa một bước suy luận, thay vì chỉ bỏ nhánh và thử lựa chọn khác.

Đầu vào của Revision Module:

- Problem và State hiện tại.
- Thought hoặc bước suy luận cần xem xét lại.
- Feedback từ Evaluator, Validator hoặc lỗi thực thi.
- Các ràng buộc phải giữ nguyên.
- Lịch sử Revision của Node để tránh lặp lại cùng một đề xuất.

Đầu ra:

- Một hoặc nhiều Revised Thought candidates.
- Giải thích ngắn gọn nội dung đã thay đổi.
- Tham chiếu đến Node/State nguồn.
- Không tự xác nhận tính đúng đắn của kết quả.

Quy tắc bắt buộc:

- Revision phải tạo Node mới hoặc State version mới; không ghi đè State cũ.
- Node mới phải có provenance trỏ về Node được sửa và ghi rõ quan hệ `revision_of`.
- Giới hạn số lần Revision trên mỗi Node/nhánh và toàn phiên tìm kiếm.
- Phát hiện vòng lặp Revision bằng fingerprint hoặc nội dung chuẩn hóa.
- Mọi Revised State vẫn phải qua Evaluator và Validator như State thông thường.
- Nếu Revision thất bại hoặc hết ngân sách, quay lui sang nhánh khác; không lặp vô hạn.

Revision không đồng nghĩa với việc yêu cầu LLM viết lại toàn bộ lịch sử. Chỉ phần Thought/State được chọn mới được sửa, trừ khi bài toán cho phép tái lập toàn bộ State.

### 6.3.3. Recovery — khôi phục nhánh và checkpoint

Recovery cho phép tiếp tục các nhánh đã bị tạm dừng hoặc khôi phục phiên tìm kiếm từ checkpoint.

Các trường hợp sử dụng:

- Beam Search tạm giữ một số nhánh ngoài beam hiện tại để có thể phục hồi khi nhánh ưu tiên thất bại.
- Một nhánh bị suspend vì giới hạn ngân sách cục bộ nhưng chưa bị xác định là invalid.
- Phiên chạy bị dừng do timeout hoặc lỗi hạ tầng và cần tiếp tục từ checkpoint.
- Một nhánh từng bị prune theo heuristic cần được xem xét lại theo chính sách recovery.

Phân loại trạng thái nhánh:

| Trạng thái | Ý nghĩa | Có thể Recovery? |
|---|---|---|
| active | Đang nằm trong phạm vi tìm kiếm | Không cần |
| suspended | Tạm dừng, chưa kết luận thất bại | Có |
| pruned | Bị loại do chính sách cắt tỉa | Có, nếu cấu hình cho phép |
| failed | Đã xác định không hợp lệ hoặc không thể tiếp tục | Chỉ khi có Revision/điều kiện mới cho phép |
| exhausted | Không còn thao tác mở rộng hợp lệ | Chỉ khi có candidates hoặc chính sách mới |
| solved | Đã được Validator xác nhận hợp lệ | Không cần |

Recovery không được tự động hồi sinh Node có trạng thái invalid đã được Validator xác nhận, trừ khi dữ liệu đầu vào, quy tắc Validator hoặc phiên bản bài toán đã thay đổi. Mọi lần Recovery phải có lý do, nguồn kích hoạt và số lần thực hiện.

### 6.3.4. Chính sách phối hợp ba cơ chế

Thứ tự xử lý mặc định đề xuất:

1. Nếu Validator trả về `valid`, kết thúc nhánh với trạng thái solved.
2. Nếu Validator trả về `invalid`, đánh dấu nhánh failed; thử Revision nếu còn ngân sách và lỗi có khả năng sửa được.
3. Nếu Revision tạo State mới, đưa State mới qua vòng Evaluate/Validate bình thường.
4. Nếu Revision không khả dụng hoặc thất bại, Backtracking sang lựa chọn chưa thử.
5. Nếu frontier cạn nhưng còn nhánh suspended/pruned đủ điều kiện, Recovery có thể đưa nhánh đó trở lại frontier.
6. Nếu không còn nhánh khả dụng hoặc hết ngân sách toàn cục, kết thúc và báo rõ lý do.

Đây là policy mặc định, không phải thứ tự bắt buộc cho mọi chiến lược. Search Strategy có thể tùy biến thứ tự ưu tiên nhưng phải giữ nguyên các bất biến về validation, provenance và ngân sách.

## 6.4. Mô hình dữ liệu và trạng thái phục hồi

Node cần bổ sung các trường khái niệm sau:

```python
Node:
    id
    parent_id
    child_ids
    state
    thought
    depth
    score
    validation_status
    branch_status
    revision_of
    revision_count
    backtrack_count
    recovery_count
    prune_reason
    checkpoint_id
```

Đây là mô hình khái niệm, không phải API đã chốt. Có thể chuẩn hóa thành dataclass/Pydantic model trong giai đoạn triển khai.

Các loại sự kiện cần ghi trong Search History:

- `node_generated`
- `node_evaluated`
- `validation_completed`
- `branch_failed`
- `backtrack_started` / `backtrack_completed`
- `revision_requested` / `revision_created` / `revision_failed`
- `branch_suspended` / `branch_pruned`
- `branch_recovered`
- `checkpoint_saved` / `checkpoint_loaded`

Mỗi sự kiện nên chứa timestamp, search_id, node_id, parent_id nếu có, reason, strategy và ngân sách còn lại. Không ghi API key hoặc dữ liệu bí mật vào history.

## 6.5. Tích hợp với từng Search Strategy

| Strategy | Backtracking | Revision | Recovery |
|---|---|---|---|
| DFS | Cơ chế tự nhiên: pop stack về tổ tiên gần nhất còn nhánh chưa thử | Tạo Child/Node thay thế, sau đó tiếp tục DFS | Đẩy nhánh đã suspend trở lại stack theo policy |
| BFS | Chuyển sang Node khác trong frontier; có thể truy về tổ tiên để tìm lựa chọn chưa thử | Thêm Node phiên bản mới vào tầng phù hợp | Đưa nhánh được khôi phục vào frontier theo depth/order |
| Beam Search | Chuyển sang nhánh cạnh tranh còn được giữ hoặc tìm alternative tại điểm phân nhánh | Candidate sửa đổi phải được chấm điểm và cạnh tranh beam như Node mới | Cần lưu trữ ngoài beam (archive) nếu muốn khôi phục nhánh đã bị prune |
| Best-First | Lấy Node khả dụng tiếp theo từ priority queue; không nhất thiết đi ngược đường đi | Đưa Node sửa đổi vào priority queue với score mới | Nạp nhánh phục hồi vào priority queue sau khi đánh giá lại nếu cần |

**Lưu ý:** Với BFS và Best-First Search, chuyển sang Node khác không nhất thiết là backtracking theo nghĩa DFS. Framework nên phân biệt `frontier selection` với `ancestor backtracking` trong log và API.

## 6.6. Checkpoint và tiếp tục phiên tìm kiếm

Checkpoint cần lưu đủ dữ liệu để khôi phục trạng thái logic của phiên tìm kiếm:

- Problem và cấu hình tìm kiếm đã chuẩn hóa.
- Toàn bộ Node cần thiết để tái lập cây, gồm Parent/Child và trạng thái nhánh.
- Frontier, stack hoặc priority queue theo strategy.
- Archive của các nhánh suspended/pruned nếu Recovery được bật.
- Bộ đếm ngân sách: LLM calls, token nếu có, số Node, Revision và Recovery.
- Search History cursor hoặc danh sách event đã ghi.
- Phiên bản schema, strategy và adapter cần thiết để kiểm tra tương thích.

Nguyên tắc:

- Checkpoint phải có version/schema version.
- Ghi checkpoint theo cách an toàn: ghi bản mới hoàn chỉnh rồi mới công bố checkpoint đó là hợp lệ.
- Không ghi đè checkpoint tốt cuối cùng trước khi checkpoint mới được xác minh.
- Khi resume, kiểm tra tính tương thích của cấu hình, schema và adapter.
- Không mặc định có thể tái hiện kết quả LLM giống hệt; lưu output đã nhận để bảo toàn lịch sử.
- Nếu không thể khôi phục chính xác frontier, phải dừng với lỗi rõ ràng thay vì âm thầm bắt đầu một phiên mới.

## 6.7. Giới hạn chống lặp và chống bùng nổ chi phí

Cần có các giới hạn riêng:

- `max_backtracks`: số lần quay lui tối đa.
- `max_revisions_per_node`: số lần sửa trên mỗi Node.
- `max_revisions_total`: tổng số lần sửa trong phiên.
- `max_recoveries`: số lần khôi phục tối đa.
- `max_archived_nodes`: số Node tối đa được giữ ngoài frontier.
- `max_checkpoint_count`: số checkpoint được giữ theo policy.
- `max_llm_calls`, `max_tokens`, `timeout_seconds`: ngân sách toàn cục.

Deduplication cần xét cả State được tạo bởi Revision và Recovery, không chỉ chuỗi Thought nguyên văn. Fingerprint phải dựa trên biểu diễn State được chuẩn hóa theo bài toán; framework tổng quát nên cho phép cung cấp hàm fingerprint riêng. Không được tự ý gộp hai State chỉ vì văn bản gần giống nhau nếu việc đó có thể làm thay đổi ngữ nghĩa.

## 7. Thiết kế DSPy

DSPy chịu trách nhiệm định nghĩa các tác vụ ngôn ngữ dưới dạng Signature và Module.

Các Signature dự kiến:

| Signature | Input | Output |
|---|---|---|
| GenerateThoughts | Problem, State, constraints | Thought candidates |
| EvaluateState | Problem, State, evaluation criteria | Score, rationale, status |
| ReviseThoughts | Problem, State, target Thought, feedback, constraints, revision history | Revised candidates, change rationale |

Nguyên tắc triển khai:

- Ưu tiên output có cấu trúc thay vì yêu cầu mô hình trả về văn bản tự do rồi tách dòng.
- Ràng buộc kiểu dữ liệu và kiểm tra output trước khi đưa vào Search Engine.
- Prompt/Signature phải có thể thay thế và tối ưu độc lập.
- Cấu hình LM, temperature và giới hạn output ở lớp cấu hình.
- Không đặt API key trong mã nguồn hoặc tài liệu.
- Có thể dùng DSPy optimizer ở giai đoạn sau, khi đã có tập dữ liệu và metric đánh giá đáng tin cậy.
- Revision Module chỉ đề xuất thay đổi; không tự sửa Node hiện hữu và không bỏ qua Validator.
- Lưu prompt/input/output của Revision theo chính sách bảo mật và quan sát để truy vết nguyên nhân sửa đổi.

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
│   ├── reviser.py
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
├── recovery/
│   ├── backtracking.py
│   ├── revision.py
│   ├── archive.py
│   └── checkpoint.py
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
    max_backtracks=50,
    max_revisions_per_node=2,
    max_revisions_total=20,
    max_recoveries=10,
    max_archived_nodes=200,
    checkpoint_enabled=True,
    timeout_seconds=120,
)
```

Các giá trị trên chỉ là ví dụ để minh họa cấu hình, không phải benchmark hoặc mặc định đã được kiểm chứng. Cấu hình thực tế cần cho phép tắt riêng Backtracking, Revision hoặc Recovery; checkpoint và archive có thể cần lưu trữ bền vững khi chạy dài.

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
- Backtracking quay về đúng điểm phân nhánh gần nhất còn lựa chọn chưa thử.
- Revision tạo Node/State mới, giữ nguyên Node nguồn và ghi provenance.
- Revision không vượt giới hạn mỗi Node/toàn phiên và không lặp vô hạn.
- Recovery chỉ đưa nhánh đủ điều kiện trở lại frontier; nhánh invalid không được hồi sinh tùy tiện.
- Checkpoint/resume bảo toàn cây, frontier/stack/priority queue, archive và bộ đếm ngân sách.
- Lịch sử ghi đủ sự kiện Backtracking, Revision, Recovery và checkpoint.

### 10.2. Integration tests

- DSPy Generator trả về candidates đúng schema.
- DSPy Evaluator trả về kết quả hợp lệ.
- Search Engine hoạt động với mock Generator/Evaluator mà không cần API key.
- Có thể thay DSPy adapter bằng adapter giả lập mà không thay đổi Search Engine.
- Lỗi từ LLM được xử lý và ghi nhận, không làm sai lệch trạng thái cây.
- Revision adapter trả về candidates đúng schema và được Search Engine đánh giá/kiểm chứng lại.
- Có thể lưu và resume checkpoint bằng mock components, không cần API key.

### 10.3. KPI nghiệm thu

| KPI | Mục tiêu | Bằng chứng |
|---|---|---|
| Tách lớp | Core và Search không import DSPy | Kiểm tra dependency/import |
| Chiến lược | BFS và Beam Search vượt qua bộ unit test | Kết quả pytest |
| Tính đúng đắn | Validator được gọi trước khi công nhận lời giải | Unit/integration tests |
| Truy vết | Mỗi Node có thể truy ngược Parent và lịch sử | Tree/history tests |
| Ngân sách | Giới hạn Node, LLM calls, Revision, Recovery và timeout được thực thi | Budget tests |
| Quay lui | Quay về đúng điểm phân nhánh và thử lựa chọn chưa khám phá | Backtracking tests |
| Revision | Tạo phiên bản mới, giữ provenance và không ghi đè State cũ | Revision tests |
| Recovery | Khôi phục nhánh/checkpoint đúng trạng thái và không hồi sinh kết quả invalid | Recovery tests |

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
- Bổ sung Backtracking, Revision, branch archive và Recovery.
- Bổ sung checkpoint/resume có version và kiểm tra tương thích.
- Đánh giá chất lượng trên các bài toán mẫu độc lập.

**Điều kiện hoàn thành:** Có thể so sánh các chiến lược trên cùng một tập bài toán và cùng giới hạn ngân sách.

## 12. Quyết định thiết kế cần giữ nhất quán

1. Thought, State và Node là ba khái niệm riêng biệt.
2. Search Engine không phụ thuộc DSPy.
3. Evaluator chỉ định hướng tìm kiếm; Validator mới xác minh lời giải.
4. BFS vét cạn và Beam Search có cắt tỉa phải là hai chế độ phân biệt.
5. Mọi giới hạn tìm kiếm phải quan sát và kiểm thử được.
6. Framework không phụ thuộc vào một bài toán hoặc một nhà cung cấp LLM cụ thể.
7. Backtracking, Revision và Recovery là ba cơ chế độc lập, có API, trạng thái và sự kiện riêng.
8. Revision tạo Node/State mới; không sửa đổi lịch sử hoặc ghi đè State nguồn.
9. Pruned/suspended không đồng nghĩa với deleted; khả năng Recovery phụ thuộc policy và trạng thái validation.
10. Checkpoint phải bảo toàn trạng thái logic của Search Strategy và ngân sách; không âm thầm khởi động lại khi resume thất bại.
11. Mọi cơ chế phục hồi đều chịu giới hạn ngân sách toàn cục và giới hạn riêng.

## 13. Tài liệu tham khảo

- Yao, S., Yu, D., Zhao, J., Shafran, I., Griffiths, T., Cao, Y., & Narasimhan, K. (2023). *Tree of Thoughts: Deliberate problem solving with large language models*. arXiv. https://arxiv.org/abs/2305.10601
- Princeton NLP. (n.d.). *Tree of Thoughts implementation*. GitHub. https://github.com/princeton-nlp/tree-of-thought-llm
- DSPy. (n.d.). *DSPy documentation*. https://dspy.ai/
