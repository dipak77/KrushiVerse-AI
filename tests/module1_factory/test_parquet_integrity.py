from __future__ import annotations

from core.lake.parquet import write_parquet_rows


def test_parquet_writer_is_binary_or_reports_failure(tmp_path):
    path = tmp_path / "records.parquet"
    result = write_parquet_rows(
        path,
        [{"question": "q", "answer": "a", "metadata": {"source": "test"}}],
    )
    if result["ok"]:
        payload = path.read_bytes()
        assert payload[:4] == b"PAR1"
        assert payload[-4:] == b"PAR1"
        assert result["engine"] in {"pyarrow", "pandas"}
    else:
        assert not path.exists()
        assert result["error"]
