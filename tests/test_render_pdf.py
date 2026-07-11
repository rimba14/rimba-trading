import os
import pytest
from unittest.mock import MagicMock, patch
from render_pdf import generate_stable_pdf, StablePDF

def test_generate_stable_pdf(tmp_path):
    # Create a temporary input file with short and very long lines
    src_file = tmp_path / "test_report.md"
    dst_file = tmp_path / "test_report.pdf"

    long_line = "This is a very long line that should be wrapped to prevent it from exceeding the multi_cell width boundary. " * 3
    content = f"Short line\n{long_line}\nAnother line"

    src_file.write_text(content, encoding='utf-8')

    # We want to assert that textwrap.wrap is actually called on long lines and multi_cell is called with wrapped segments
    with patch('fpdf.FPDF.multi_cell') as mock_multi_cell, \
         patch('fpdf.FPDF.output') as mock_output:

        generate_stable_pdf(str(src_file), str(dst_file))

        # Verify output was called to generate the file
        mock_output.assert_called_once_with(str(dst_file))

        # Verify multi_cell was called
        assert mock_multi_cell.call_count > 0

        # Check that none of the calls to multi_cell passed a string longer than 80 characters
        for call in mock_multi_cell.call_args_list:
            segment_arg = call[0][2] if len(call[0]) > 2 else call[1].get('text', call[0][1] if len(call[0]) > 1 else '')
            # Depending on fpdf2 version, signature can be (w, h, txt=...)
            # fpdf2 signature for multi_cell: multi_cell(w, h=None, txt="", border=0, align="J", fill=False, split_only=False, link="", ln=0, max_line_height=None)
            assert len(segment_arg) <= 80
