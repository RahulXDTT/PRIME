import pytest

from prime.tools.sandbox_tools import run_python_in_sandbox


@pytest.mark.skip(reason="Requires prime-sandbox Docker image – not available in CI/dev env")
def test_sandbox_runs_python():
    res = run_python_in_sandbox("print('hello')", timeout_sec=30)
    assert res.exit_code == 0
    assert "hello" in res.stdout
