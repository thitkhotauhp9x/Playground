# Depth-First Search (DFS) trong Tree of Thoughts

> Tài liệu giải thích thuật toán DFS và cách áp dụng nó vào Tree of Thoughts (ToT) sử dụng DSPy.
>
> Đối tượng đọc: người đã biết khái niệm cây tìm kiếm cơ bản, nhưng cần hiểu cách DFS vận hành, quay lui và phối hợp với LLM.
>
> Trạng thái: Tài liệu thiết kế/giải thích; chưa triển khai mã nguồn.

## 1. DFS là gì?

Depth-First Search (DFS), hay tìm kiếm theo chiều sâu, là thuật toán duyệt cây/đồ thị bằng cách **đi sâu hết mức có thể trên một nhánh trước khi quay lại thử nhánh khác**.

Hãy tưởng tượng bạn đang đi trong một mê cung:

1. Tại ngã rẽ, chọn một lối đi.
2. Tiếp tục đi theo lối đó và các ngã rẽ tiếp theo.
3. Nếu gặp ngõ cụt, quay lại ngã rẽ gần nhất còn lối chưa thử.
4. Chọn lối khác và tiếp tục.

DFS hoạt động theo nguyên tắc đó. Nó không cần khám phá toàn bộ các nhánh ở cùng một độ sâu trước khi đi sâu hơn.

## 2. Cấu trúc cây ví dụ

Giả sử Generator tạo ra hai lựa chọn ở Root:

- A: thử cách giải thứ nhất.
- B: thử cách giải thứ hai.

Từ A, Generator tạo A1 và A2. Từ A1 tiếp tục tạo A1a và A1b.

```mermaid
flowchart TD
    R[Root] --> A[A]
    R --> B[B]
    A --> A1[A1]
    A --> A2[A2]
    A1 --> A1a[A1a]
    A1 --> A1b[A1b]
    B --> B1[B1]
    B --> B2[B2]
```

Nếu thứ tự ưu tiên là A trước B, rồi A1 trước A2, DFS có thể thăm theo thứ tự:

```text
Root → A → A1 → A1a → (quay lui) → A1b
     → (quay lui) → A2 → (quay lui) → B → B1 → B2
```

Đây là thứ tự minh họa. Thứ tự thực tế phụ thuộc vào cách Search Strategy sắp xếp candidates.

## 3. DFS sử dụng Stack như thế nào?

DFS thường dùng cấu trúc dữ liệu Stack (ngăn xếp), hoạt động theo nguyên tắc LIFO:

**Last In, First Out** — phần tử được đưa vào sau cùng sẽ được lấy ra trước.

Ví dụ:

1. Đưa B vào Stack.
2. Đưa A vào Stack.
3. Lấy A ra trước vì A được đưa vào sau.
4. Mở rộng A và đưa các con của A vào Stack.
5. Tiếp tục lấy Node mới nhất để đi sâu.

Với quy ước candidates được xếp theo thứ tự ưu tiên giảm dần, cần push theo thứ tự ngược lại để candidate ưu tiên cao nhất được pop trước.

Ví dụ Stack (đáy ở bên trái):

| Thao tác | Stack |
|---|---|
| Bắt đầu | [Root] |
| Pop Root, push B rồi A | [B, A] |
| Pop A, push A2 rồi A1 | [B, A2, A1] |
| Pop A1, push A1b rồi A1a | [B, A2, A1b, A1a] |
| Pop A1a | [B, A2, A1b] |

DFS tiếp tục từ A1a trước. Khi nhánh này kết thúc, Stack giữ sẵn các lựa chọn còn lại để thuật toán quay lui mà không phải tạo lại toàn bộ cây.

## 4. DFS trong Tree of Thoughts khác DFS thông thường ở đâu?

DFS cổ điển thường duyệt các cạnh đã tồn tại trong một cây/đồ thị. Trong ToT, cây không nhất thiết tồn tại đầy đủ từ đầu:

- Thought Generator dùng LLM để tạo các Thought con khi một Node được mở rộng.
- State Evaluator ước lượng mức độ triển vọng của các State.
- Search Strategy quyết định thứ tự duyệt.
- Solution Validator kiểm tra lời giải có thực sự hợp lệ hay không.

Luồng xử lý:

```mermaid
flowchart TD
    A[Pop Node from Stack] --> B[Generate child Thoughts]
    B --> C[Create child States]
    C --> D[Evaluate / order children]
    D --> E{Candidate is solution?}
    E -->|Valid| F[Return solution]
    E -->|No| G[Push children in reverse priority order]
    G --> H{Stack empty?}
    H -->|No| A
    H -->|Yes| I[Search exhausted]
```

Một vòng lặp DFS-ToT tổng quát:

1. Lấy Node trên đỉnh Stack.
2. Kiểm tra Node đã được xử lý hoặc có thể mở rộng không.
3. Gọi Generator để sinh Thought candidates.
4. Tạo State/Node con.
5. Dùng Evaluator để sắp xếp candidates nếu chiến lược yêu cầu ưu tiên heuristic.
6. Kiểm tra candidates có khả năng là lời giải bằng Validator.
7. Nếu chưa tìm thấy lời giải, đưa các Node con vào Stack theo thứ tự phù hợp.
8. Nếu nhánh hiện tại không còn Node con, Stack tự đưa thuật toán về nhánh gần nhất còn lựa chọn.
9. Dừng khi tìm thấy lời giải hợp lệ, Stack rỗng hoặc hết ngân sách.

**Lưu ý:** Evaluator chỉ giúp sắp xếp thứ tự khám phá. Điểm cao không chứng minh State đúng. Validator mới là thành phần xác nhận lời giải.

## 5. Backtracking trong DFS

Backtracking (quay lui) là phần tự nhiên trong DFS.

Ví dụ:

```mermaid
flowchart TD
    R[Root] --> A[A]
    R --> B[B]
    A --> A1[A1]
    A --> A2[A2]
    A1 --> X[A1a: dead end]
    X -. backtrack .-> A1
    A1 -. no more child .-> A
    A --> A2
    A2 --> S[Solution]
```

Diễn giải:

1. DFS đi từ Root đến A, rồi A1, rồi A1a.
2. Validator xác nhận A1a không hợp lệ hoặc A1a không thể mở rộng.
3. DFS kết thúc nhánh A1a.
4. Stack đưa thuật toán trở lại lựa chọn còn lại: A1b nếu có; nếu không thì quay về A.
5. DFS thử A2.
6. Nếu A2 dẫn đến lời giải hợp lệ, thuật toán kết thúc.

Cần phân biệt:

- **Backtracking:** quay về nhánh cha/điểm phân nhánh để thử lựa chọn khác.
- **Revision:** yêu cầu LLM tạo một Thought thay thế dựa trên feedback; kết quả phải là Node/State mới.
- **Recovery:** khôi phục nhánh đã tạm dừng hoặc bị prune, hoặc khôi phục phiên từ checkpoint.

DFS không cần xóa Node đã thất bại. Lịch sử vẫn được giữ để truy vết và tránh lặp lại.

## 6. Vai trò của Evaluator và thứ tự candidates

DFS không bắt buộc phải dùng LLM Evaluator. Có ba cách xếp thứ tự:

| Cách | Hành vi | Khi phù hợp |
|---|---|---|
| Theo thứ tự Generator | Thử candidates theo thứ tự LLM trả về | Baseline đơn giản |
| Heuristic-first | Sắp xếp score cao trước | Muốn ưu tiên nhánh có vẻ triển vọng |
| Domain ordering | Dùng quy tắc riêng của bài toán | Có kiến thức miền rõ ràng |

Nếu dùng score của Evaluator:

- Score chỉ là heuristic.
- Không được loại bỏ tất cả nhánh điểm thấp nếu muốn DFS có cơ hội quay lui đầy đủ.
- Có thể ưu tiên nhánh điểm cao trước nhưng vẫn giữ các nhánh còn lại trong Stack.
- Nếu áp dụng pruning, phải ghi lý do và quyết định có lưu nhánh vào archive để Recovery hay không.

**DFS ưu tiên một nhánh trước, không có nghĩa là chỉ giữ duy nhất một nhánh.** Stack giữ các lựa chọn chưa thử để có thể quay lui.

## 7. DFS có tìm được lời giải tốt nhất không?

Không nhất thiết.

DFS có thể tìm thấy một lời giải hợp lệ đầu tiên, nhưng lời giải đó không nhất thiết:

- Có đường đi ngắn nhất.
- Có score cao nhất trong toàn bộ cây.
- Có chi phí thấp nhất.
- Là lời giải tối ưu theo tiêu chí của bài toán.

Nếu dừng ngay khi gặp lời giải hợp lệ đầu tiên, DFS tối ưu cho mục tiêu tìm một lời giải sớm, không phải tìm lời giải tốt nhất.

Nếu cần so sánh nhiều lời giải:

1. Lưu các lời giải đã được Validator xác nhận.
2. Tiếp tục tìm kiếm trong giới hạn ngân sách.
3. So sánh theo objective/metric của bài toán.
4. Chỉ kết thúc khi đạt điều kiện dừng đã định nghĩa.

Không nên dùng Evaluator LLM làm bằng chứng duy nhất để tuyên bố lời giải tối ưu.

## 8. Độ phức tạp và giới hạn

Với:

- (b): số nhánh con trung bình của mỗi Node (branching factor).
- (m): độ sâu tối đa của cây.

Trong trường hợp xấu nhất, cây tìm kiếm có thể có số Node tăng theo cấp số nhân, xấp xỉ (O(b^m)).

| Thuộc tính | DFS |
|---|---|
| Thời gian xấu nhất | (O(b^m)) |
| Bộ nhớ cho Stack/đường đi | Thường khoảng (O(bm)) nếu chỉ giữ đường đi và các lựa chọn anh em |
| Tìm lời giải ngắn nhất | Không đảm bảo |
| Hoàn chỉnh | Có điều kiện: cây hữu hạn hoặc có giới hạn độ sâu, xử lý chu trình và không bỏ sót nhánh |
| Tối ưu | Không đảm bảo |

Trong ToT, tổng chi phí còn phụ thuộc vào số lần gọi LLM, token, latency và chi phí Evaluator/Validator. Vì vậy cần giới hạn:

- `max_depth`
- `max_nodes`
- `max_llm_calls`
- `max_tokens`
- `timeout_seconds`
- `max_backtracks`
- `max_revisions_total`

### 8.1. Chu trình và trạng thái trùng lặp

Nếu một State có thể dẫn quay về chính nó hoặc một State tương đương, DFS có nguy cơ lặp vô hạn.

Cần có:

- `visited` hoặc state fingerprint phù hợp với bài toán.
- Giới hạn độ sâu.
- Chính sách xử lý State đang nằm trên đường đi hiện tại.
- Phân biệt State trùng lặp thật sự với hai State có văn bản gần giống nhưng ngữ nghĩa khác nhau.

Trong bài toán mà cùng một State có thể được tiếp cận từ nhiều đường đi, cần quyết định rõ có lưu một Node dùng chung (đồ thị) hay giữ nhiều Node riêng trong cây để bảo toàn provenance.

## 9. So sánh DFS với BFS và Beam Search

| Tiêu chí | DFS | BFS | Beam Search |
|---|---|---|---|
| Thứ tự | Đi sâu một nhánh trước | Theo từng tầng | Theo tầng, giữ top-k |
| Cấu trúc chính | Stack | Queue | Frontier giới hạn |
| Quay lui | Tự nhiên qua Stack | Chuyển Node trong frontier; không nhất thiết quay lui tổ tiên | Chuyển nhánh trong beam; nhánh bị prune cần archive nếu muốn khôi phục |
| Bộ nhớ | Thường thấp hơn BFS | Có thể rất lớn | Bị giới hạn bởi beam width (ngoài archive) |
| Lời giải đầu tiên | Có thể ở nhánh sâu | Theo độ sâu nông nhất nếu duyệt đầy đủ | Phụ thuộc score và beam |
| Tìm tối ưu | Không đảm bảo | Có điều kiện với chi phí đồng nhất | Không đảm bảo |

## 10. DFS nên được triển khai thế nào trong framework ToT?

Các trách nhiệm nên được chia như sau:

| Thành phần | Trách nhiệm |
|---|---|
| DFS Strategy | Quản lý Stack, chọn Node tiếp theo, backtrack khi hết nhánh |
| Thought Generator | Sinh các candidates cho Node đang mở rộng |
| State Evaluator | Tùy chọn sắp xếp candidates theo heuristic |
| Solution Validator | Xác nhận lời giải |
| Recovery Manager | Khôi phục nhánh suspended/pruned theo policy |
| Revision Module | Tạo candidates thay thế từ feedback |
| Search History | Ghi lại push/pop, mở rộng, backtracking, revision và recovery |

DFS Strategy không nên tự gọi DSPy trực tiếp. Nó chỉ làm việc thông qua các interface của framework.

### 10.1. Pseudocode

```text
DFS(problem):
    root = create_root(problem)
    stack = [root]
    visited = empty_set

    while stack is not empty:
        check_global_budget()

        node = stack.pop()

        if node is already processed:
            continue

        mark node as active

        if validator(node.state) == valid:
            return verified_solution(node)

        if node.depth >= max_depth:
            mark node as exhausted
            record_backtrack_if_needed()
            continue

        candidates = generator(node.state)
        candidates = remove_duplicates(candidates)
        candidates = evaluator_order(candidates)

        if candidates is empty:
            mark node as exhausted
            record_backtrack_if_needed()
            continue

        for candidate in reverse(candidates):
            child = create_child(node, candidate)

            if child.state is not already visited:
                stack.push(child)

    return search_exhausted
```

Đây là pseudocode để giải thích luồng điều khiển, không phải implementation đã kiểm thử. Trong triển khai thật, cần xác định rõ thời điểm đánh dấu visited, cách xử lý State trùng lặp, trạng thái validation inconclusive, Revision và Recovery.

## 11. Khi nào nên chọn DFS cho ToT?

DFS phù hợp khi:

- Một hướng suy luận có thể được khai triển sâu thành lời giải.
- Muốn giới hạn bộ nhớ của frontier.
- Muốn thử hoàn chỉnh từng hướng trước khi chuyển sang hướng khác.
- Có giới hạn độ sâu hoặc điều kiện phát hiện dead-end.
- Có cơ chế Backtracking đủ tin cậy.

DFS kém phù hợp khi:

- Lời giải thường nằm ở độ sâu nông nhưng có rất nhiều nhánh sâu.
- Cần tìm lời giải ngắn nhất.
- Heuristic của Evaluator không đáng tin và việc đi sâu sai nhánh rất tốn kém.
- Cần giữ nhiều hướng cạnh tranh đồng thời; khi đó Beam Search có thể phù hợp hơn.

## 12. Checklist kiểm thử DFS

- [ ] DFS dùng LIFO và pop đúng Node mới được push gần nhất.
- [ ] Candidate ưu tiên cao nhất được mở rộng trước theo policy.
- [ ] Khi gặp dead-end, DFS quay lui và thử lựa chọn anh em chưa khám phá.
- [ ] Node đã xử lý không bị mở rộng lặp vô hạn.
- [ ] Validator `valid` kết thúc bằng lời giải đã xác minh.
- [ ] Validator `invalid` không được coi là lời giải.
- [ ] Validator `inconclusive` không bị diễn giải thành valid.
- [ ] Giới hạn độ sâu, số Node, LLM calls và timeout được thực thi.
- [ ] Revision tạo Node mới và không ghi đè Node nguồn.
- [ ] Recovery đưa nhánh đủ điều kiện trở lại Stack theo policy.
- [ ] Search History ghi được đường đi và các lần Backtracking.
- [ ] Có thể checkpoint/resume Stack mà không mất các nhánh chưa thử.

## 13. Tài liệu tham khảo

- Cormen, T. H., Leiserson, C. E., Rivest, R. L., & Stein, C. (2022). *Introduction to algorithms* (4th ed.). MIT Press.
- Yao, S., Yu, D., Zhao, J., Shafran, I., Griffiths, T., Cao, Y., & Narasimhan, K. (2023). *Tree of Thoughts: Deliberate problem solving with large language models*. arXiv. https://arxiv.org/abs/2305.10601
- Princeton NLP. (n.d.). *Tree of Thoughts implementation*. GitHub. https://github.com/princeton-nlp/tree-of-thought-llm
- DSPy. (n.d.). *DSPy documentation*. https://dspy.ai/
