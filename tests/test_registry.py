import pytest

from tools.filesystem import ProjectFilesystem
from tools.registry import default_registry
from tools.terminal import CommandRunner


@pytest.fixture
def registry(tmp_path):
    return default_registry(ProjectFilesystem(tmp_path), CommandRunner(tmp_path))


def test_estan_las_herramientas_requeridas(registry):
    requeridas = {
        "list_files",
        "read_file",
        "write_file",
        "delete_file",
        "search_code",
        "run_command",
        "run_tests",
    }
    assert requeridas <= set(registry.names())


def test_write_y_read(registry):
    out = registry.execute("write_file", {"path": "a.txt", "content": "hola"})
    assert not out.is_error
    assert registry.execute("read_file", {"path": "a.txt"}).content == "hola"


def test_error_de_herramienta_se_convierte_en_texto(registry):
    out = registry.execute("read_file", {"path": "no_existe.txt"})
    assert out.is_error
    assert "no existe" in out.content


def test_ruta_fuera_de_la_raiz_es_error(registry):
    out = registry.execute("read_file", {"path": "../../etc/passwd"})
    assert out.is_error


def test_herramienta_desconocida(registry):
    out = registry.execute("hackear", {})
    assert out.is_error
    assert "desconocida" in out.content


def test_argumentos_invalidos(registry):
    out = registry.execute("read_file", {})
    assert out.is_error
    assert "Argumentos inválidos" in out.content


def test_lista_vacia_se_formatea(registry):
    assert registry.execute("list_files", {}).content == "(sin resultados)"


def test_run_command(registry):
    out = registry.execute("run_command", {"command": "echo hola"})
    assert not out.is_error
    assert "hola" in out.content


def test_comando_peligroso_devuelve_error(registry):
    out = registry.execute("run_command", {"command": "rm -rf algo"})
    assert out.is_error
    assert "aprobación" in out.content


def test_subset_limita_las_herramientas(registry):
    solo_lectura = registry.subset(["read_file", "list_files"])
    assert solo_lectura.names() == ["read_file", "list_files"]
    out = solo_lectura.execute("write_file", {"path": "a.txt", "content": "x"})
    assert out.is_error


def test_subset_con_nombre_inexistente(registry):
    with pytest.raises(KeyError):
        registry.subset(["no_existe"])
