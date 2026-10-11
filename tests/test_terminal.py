import sys

import pytest

from tools.errors import ApprovalRequiredError, ToolError
from tools.terminal import CommandRunner, is_dangerous


@pytest.fixture
def runner(tmp_path):
    return CommandRunner(tmp_path)


def py(code: str) -> list[str]:
    return [sys.executable, "-c", code]


def test_ejecuta_y_captura_salida(runner):
    result = runner.run_command(py("print('hola')"))
    assert result.ok
    assert result.stdout == "hola\n"


def test_exit_code_distinto_de_cero(runner):
    result = runner.run_command(py("import sys; sys.exit(3)"))
    assert not result.ok
    assert result.exit_code == 3


def test_ejecuta_en_la_raiz_del_proyecto(runner, tmp_path):
    result = runner.run_command(py("import os; print(os.getcwd())"))
    assert result.stdout.strip() == str(tmp_path.resolve())


def test_timeout_corta_el_comando(tmp_path):
    runner = CommandRunner(tmp_path, timeout=0.5)
    result = runner.run_command(py("import time; time.sleep(5)"))
    assert result.timed_out
    assert not result.ok


def test_comando_inexistente(runner):
    with pytest.raises(ToolError):
        runner.run_command("este_comando_no_existe_123")


def test_comando_mal_formado(runner):
    with pytest.raises(ToolError):
        runner.run_command("echo 'sin cerrar")


def test_trunca_salida_larga(tmp_path):
    runner = CommandRunner(tmp_path, max_output_chars=100)
    result = runner.run_command(py("print('x' * 5000)"))
    assert "truncada" in result.stdout
    assert len(result.stdout) < 300


@pytest.mark.parametrize(
    "command",
    [
        "rm -rf build",
        "rm -r build",
        "git reset --hard HEAD~1",
        "git push --force",
        "git push -f origin main",
        "git clean -fd",
        "sudo ls",
        "bash -c 'ls'",
        'psql -c "DROP DATABASE prod"',
        "chmod -R 777 /",
    ],
)
def test_comandos_peligrosos_requieren_aprobacion(runner, command):
    with pytest.raises(ApprovalRequiredError):
        runner.run_command(command)


@pytest.mark.parametrize(
    "argv",
    [
        ["ls", "-la"],
        ["git", "status"],
        ["git", "push", "origin", "feature"],
        ["rm", "archivo.txt"],
        ["pytest", "-q"],
    ],
)
def test_comandos_seguros_no_se_marcan(argv):
    assert is_dangerous(argv) is None


def test_peligroso_con_aprobacion_se_ejecuta(tmp_path):
    (tmp_path / "build").mkdir()
    llamadas = []

    def aprobar(command, reason):
        llamadas.append((command, reason))
        return True

    runner = CommandRunner(tmp_path, approval_callback=aprobar)
    runner.run_command("rm -rf build")
    assert not (tmp_path / "build").exists()
    assert len(llamadas) == 1 and "rm -rf build" in llamadas[0][0]


def test_peligroso_rechazado_no_se_ejecuta(tmp_path):
    (tmp_path / "build").mkdir()
    runner = CommandRunner(tmp_path, approval_callback=lambda c, r: False)
    with pytest.raises(ApprovalRequiredError):
        runner.run_command("rm -rf build")
    assert (tmp_path / "build").exists()
