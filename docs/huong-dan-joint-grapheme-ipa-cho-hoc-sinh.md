# Hướng dẫn Joint Grapheme–IPA: Tìm những cách ghép chữ với âm

*Tài liệu dành cho học sinh khoảng 11 tuổi. Không cần biết lập trình hay toán SAT trước khi đọc.*

## 1. Chúng ta đang giải câu đố gì?

Một từ tiếng Anh có hai cách viết:

- **Chữ cái**: ví dụ từ `queen`.
- **Âm đọc**: ví dụ phiên âm IPA `kwiːn`.

Máy tính cần tìm xem những nhóm chữ nào tạo ra những nhóm âm nào.

Hãy tưởng tượng chúng ta có hai đoàn tàu:

- Đoàn tàu thứ nhất chở các chữ cái: `q u e e n`.
- Đoàn tàu thứ hai chở các ký hiệu âm: `k w i ː n`.

Nhiệm vụ là nối các toa chữ với các toa âm theo đúng thứ tự, không bỏ sót phần nào.

## 2. Trước hết, máy tính cần một cuốn từ điển nhỏ

Trong chương trình có một bảng tên là `PHONEME_MAPPING`. Bảng này ghi những cách ghép chữ–âm mà chương trình biết.

Ví dụ, một vài quy tắc trong bảng hiện tại là:

| Nhóm chữ | Một số âm có thể ghép |
|---|---|
| `qu` | `kw` |
| `ee` | `iː`, `eɪ` |
| `n` | `n`, `ŋ`, hoặc âm câm |

Đây giống như một cuốn từ điển gợi ý. Nó đưa ra những khả năng để máy tính thử, chứ chưa khẳng định khả năng nào đúng trong từ đang xét.

## 3. Candidate là gì?

**Candidate** (ứng viên) là một cách ghép mà máy tính tìm thấy và muốn thử.

Ví dụ:

- `qu → kw` là một candidate.
- `ee → iː` là một candidate.
- `n → n` là một candidate.

Mỗi candidate còn ghi nhớ vị trí của nhóm chữ và nhóm âm trong hai đoàn tàu.

Ví dụ với `queen` và `kwiːn`:

| Candidate | Nhóm chữ | Nhóm âm | Vị trí chữ | Vị trí âm |
|---|---|---|---|---|
| A | `qu` | `kw` | 0 đến trước 2 | 0 đến trước 2 |
| B | `ee` | `iː` | 2 đến trước 4 | 2 đến trước 4 |
| C | `n` | `n` | 4 đến trước 5 | 4 đến trước 5 |

**Mẹo đọc vị trí:** “0 đến trước 2” nghĩa là lấy vị trí 0 và 1, không lấy vị trí 2.

## 4. Máy tính tìm candidate bằng cách nào?

Máy tính làm lần lượt như một bạn nhỏ đang dò từ điển:

1. Nhìn vào từng vị trí của từ.
2. Hỏi: “Có nhóm chữ nào trong từ điển bắt đầu ở đây không?”
3. Với mỗi nhóm chữ tìm được, xem bảng gợi ý những âm nào.
4. Thử tìm từng âm đó ở mọi vị trí trong phiên âm.
5. Nếu tìm thấy, ghi lại một candidate cùng vị trí của nó.

Ví dụ, máy tính thấy nhóm chữ `ee` có thể ghép với `iː`. Nó tìm xem chuỗi `kwiːn` có đoạn `iː` ở đâu. Khi tìm thấy, nó ghi lại candidate `ee → iː`.

Máy tính chưa chọn candidate ngay. Nó chỉ thu thập các khả năng trước.

## 5. Vì sao một chỗ có thể có nhiều candidate?

Hãy nhìn hai chữ `ee` trong từ `queen`.

Trong bảng gợi ý có cả nhóm chữ `e` và nhóm chữ `ee`. Vì vậy, tại vị trí bắt đầu của `ee`, máy tính có thể tìm thấy nhiều giả thuyết, chẳng hạn:

- `e → iː`
- `ee → iː`

Cả hai đều khớp với một đoạn âm trong phiên âm. Nhưng chúng không thể cùng đại diện cho toàn bộ phần chữ đó trong một cách ghép hoàn chỉnh nếu làm chồng lấn lên nhau.

Đó là lý do chương trình cần bước tiếp theo để chọn một nhóm candidate phù hợp.

## 6. Candidate được chọn như thế nào?

Hãy tưởng tượng mỗi candidate là một đoạn đường ray nối hai nhà ga.

- Nhà ga bắt đầu là nơi chưa đọc chữ nào và chưa đọc âm nào.
- Nhà ga kết thúc là nơi đã đọc hết chữ và hết âm.
- Candidate là một đoạn ray nối từ ga này sang ga khác.

Với ví dụ đang xét, một tuyến đường minh họa là:

```text
BẮT ĐẦU
   |
   | qu → kw
   v
   |
   | ee → iː
   v
   |
   | n → n
   v
KẾT THÚC
```

Tuyến đường này đi qua toàn bộ từ `queen` và toàn bộ phiên âm `kwiːn`, theo đúng thứ tự.

Chương trình dùng một bộ giải SAT để tìm các candidate thỏa mãn những luật nối đường:

- Phải có đúng một đoạn đường rời điểm bắt đầu.
- Phải có đúng một đoạn đường đi vào điểm kết thúc.
- Ở một ga trung gian được sử dụng, phải có đường đi vào và đường đi ra.
- Không được có nhiều đường cùng đi vào hoặc cùng đi ra một ga trung gian.

Nói đơn giản: các đoạn được chọn phải nối tiếp nhau, không được tự ý rẽ thành nhiều nhánh tại cùng một ga.

## 7. Điều quan trọng cần nhớ

| Việc | Ai làm? |
|---|---|
| Đưa ra các quy tắc chữ–âm | Bảng `PHONEME_MAPPING` |
| Tìm và ghi lại các cách ghép có thể thử | Hàm `generate_joint_candidates()` |
| Đặt ra luật nối các đoạn | Hàm `build_joint_constraints()` |
| Tìm cách chọn thỏa mãn luật | Bộ giải SAT |

**Candidate không có nghĩa là đáp án đúng.** Nó chỉ là một ứng viên. Bộ giải SAT tìm cách chọn các ứng viên phù hợp với những luật đã đặt ra.

Bộ giải hiện tại chủ yếu tìm một cách chọn thỏa mãn luật; nó chưa tự chấm điểm để biết cách ghép nào là cách phát âm tốt nhất theo ngôn ngữ học. Các luật nối đường cũng đang được phát triển thêm để bảo đảm mọi candidate được chọn đều thuộc cùng một tuyến đường từ đầu đến cuối.

## 8. Tự kiểm tra xem bạn đã hiểu chưa

1. Candidate là một đáp án chắc chắn đúng hay chỉ là một khả năng?
2. Bảng `PHONEME_MAPPING` dùng để làm gì?
3. Vì sao máy tính cần ghi lại vị trí của nhóm chữ và nhóm âm?
4. Ai là người tìm candidate: hàm sinh candidate hay bộ giải SAT?
5. Nếu có hai cách ghép cùng bắt đầu ở một vị trí, máy tính có cần thử cả hai không?

### Đáp án gợi ý

1. Chỉ là một khả năng cần thử.
2. Cung cấp những cách ghép chữ–âm mà chương trình biết.
3. Để biết các đoạn có nối tiếp nhau đúng thứ tự hay không.
4. Hàm `generate_joint_candidates()` sinh candidate; SAT chọn candidate.
5. Có. Chương trình cần giữ lại các khả năng để bước chọn lựa xem xét.

---

*Ghi chú cho người đọc:* IPA là cách viết âm bằng các ký hiệu quốc tế. Dấu `ː` cho biết âm đứng trước nó được kéo dài. Trong tài liệu này, các ví dụ mô tả cách hoạt động của chương trình, không phải quy tắc phát âm đầy đủ cho mọi từ tiếng Anh.
