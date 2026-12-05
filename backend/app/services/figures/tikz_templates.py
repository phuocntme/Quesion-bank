"""Vietnamese 3D geometry TikZ template library."""

from __future__ import annotations

TIKZ_TEMPLATES: dict[str, dict[str, str]] = {
    "box_3d": {
        "code": "box_3d",
        "name": "Hình hộp chữ nhật ABCD.A'B'C'D'",
        "description": "Hình hộp đứng với các cạnh khuất nét đứt chuẩn đề thi Toán THPT.",
        "source_code": r"""\begin{tikzpicture}[scale=0.9, line join=round, line cap=round]
  \coordinate (A) at (0,0);
  \coordinate (B) at (-1.3,-1.0);
  \coordinate (C) at (2.4,-1.0);
  \coordinate (D) at (3.7,0);
  \coordinate (A1) at (0,2.7);
  \coordinate (B1) at (-1.3,1.7);
  \coordinate (C1) at (2.4,1.7);
  \coordinate (D1) at (3.7,2.7);

  \draw[dashed] (B) -- (A) -- (D) (A) -- (A1);
  \draw[thick] (B) -- (C) -- (D) (B1) -- (C1) -- (D1) -- (A1) -- cycle;
  \draw[thick] (B) -- (B1) (C) -- (C1) (D) -- (D1);

  \node[above left] at (A) {$A$};
  \node[below left] at (B) {$B$};
  \node[below right] at (C) {$C$};
  \node[right] at (D) {$D$};
  \node[above] at (A1) {$A'$};
  \node[left] at (B1) {$B'$};
  \node[below right] at (C1) {$C'$};
  \node[above right] at (D1) {$D'$};
\end{tikzpicture}""",
    },
    "prism_triangular": {
        "code": "prism_triangular",
        "name": "Lăng trụ đứng tam giác ABC.A'B'C'",
        "description": "Lăng trụ tam giác với đáy ABC nằm ngang và cạnh bên thẳng đứng.",
        "source_code": r"""\begin{tikzpicture}[scale=0.95, line join=round, line cap=round]
  \coordinate (A) at (0,0);
  \coordinate (B) at (1.5,-1.1);
  \coordinate (C) at (3.6,0);
  \coordinate (A1) at (0,2.8);
  \coordinate (B1) at (1.5,1.7);
  \coordinate (C1) at (3.6,2.8);

  \draw[dashed] (A) -- (C);
  \draw[thick] (A) -- (B) -- (C) (A1) -- (B1) -- (C1) -- cycle;
  \draw[thick] (A) -- (A1) (B) -- (B1) (C) -- (C1);

  \node[left] at (A) {$A$};
  \node[below] at (B) {$B$};
  \node[right] at (C) {$C$};
  \node[above left] at (A1) {$A'$};
  \node[above right] at (B1) {$B'$};
  \node[above right] at (C1) {$C'$};
\end{tikzpicture}""",
    },
    "pyramid_sabcd": {
        "code": "pyramid_sabcd",
        "name": "Hình chóp S.ABCD (SA vuông góc đáy)",
        "description": (
            "Hình chóp đáy ABCD có SA vuông góc với mặt phẳng đáy và ký hiệu góc vuông."
        ),
        "source_code": r"""\begin{tikzpicture}[scale=0.95, line join=round, line cap=round]
  \coordinate (A) at (0,0);
  \coordinate (B) at (-1.3,-1.2);
  \coordinate (C) at (2.3,-1.2);
  \coordinate (D) at (3.6,0);
  \coordinate (S) at (0,3.1);

  \draw[dashed] (S) -- (A) -- (B) (A) -- (D);
  \draw[thick] (S) -- (B) -- (C) -- (D) -- cycle (S) -- (C);
  \draw (0,0.28) -- (0.28,0.28) -- (0.28,0);

  \node[above] at (S) {$S$};
  \node[above left] at (A) {$A$};
  \node[below left] at (B) {$B$};
  \node[below right] at (C) {$C$};
  \node[right] at (D) {$D$};
\end{tikzpicture}""",
    },
    "tetrahedron": {
        "code": "tetrahedron",
        "name": "Tứ diện S.ABC",
        "description": "Khối tứ diện tổng quát với cạnh đáy AC nét đứt.",
        "source_code": r"""\begin{tikzpicture}[scale=0.95, line join=round, line cap=round]
  \coordinate (A) at (0,0);
  \coordinate (B) at (1.6,-1.2);
  \coordinate (C) at (3.8,0);
  \coordinate (S) at (1.4,2.8);

  \draw[dashed] (A) -- (C);
  \draw[thick] (A) -- (B) -- (C) (S) -- (A) (S) -- (B) (S) -- (C);

  \node[above] at (S) {$S$};
  \node[left] at (A) {$A$};
  \node[below] at (B) {$B$};
  \node[right] at (C) {$C$};
\end{tikzpicture}""",
    },
    "oxyz_axes": {
        "code": "oxyz_axes",
        "name": "Hệ trục tọa độ không gian Oxyz",
        "description": "Hệ trục tọa độ Descartes 3 chiều Oxyz có mũi tên và điểm mẫu M.",
        "source_code": r"""\begin{tikzpicture}[scale=0.95, >=stealth, line join=round]
  \coordinate (O) at (0,0);
  \draw[->, thick] (O) -- (-1.9,-1.4) node[below left] {$x$};
  \draw[->, thick] (O) -- (3.4,0) node[right] {$y$};
  \draw[->, thick] (O) -- (0,3.1) node[above] {$z$};

  \coordinate (Mx) at (-0.95,-0.7);
  \coordinate (My) at (2.1,0);
  \coordinate (Mxy) at (1.15,-0.7);
  \coordinate (Mz) at (0,1.9);
  \coordinate (M) at (1.15,1.2);

  \draw[dashed, gray] (Mx) -- (Mxy) -- (My) (Mxy) -- (M) -- (Mz);
  \fill (O) circle (1.5pt) node[above left] {$O$};
  \fill (M) circle (1.8pt) node[above right] {$M(x;y;z)$};
\end{tikzpicture}""",
    },
}


def list_tikz_templates() -> list[dict[str, str]]:
    """Return ordered list of built-in Vietnamese 3D geometry TikZ templates."""
    return list(TIKZ_TEMPLATES.values())
