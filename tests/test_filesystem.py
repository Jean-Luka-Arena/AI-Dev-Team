import os

import pytest

from tools.errors import PathOutsideRootError, ToolError
from tools.filesystem import ProjectFilesystem


@pytest.fixture
def fs(tmp_path):
    return ProjectFilesystem(tmp_path)


def test_write_y_read_roundtrip(fs):
    fs.write_file("hola.txt", "hola mundo")
    assert fs.read_file("hola.txt") == "hola mundo"


def test_write_crea_carpetas_intermedias(fs):
    fs.write_file("src/pkg/mod.py", "x = 1")
    assert fs.read_file("src/pkg/mod.py") == "x = 1"


def test_read_archivo_inexistente(fs):
    with pytest.raises(ToolError):
        fs.read_file("nada.txt")


def test_read_trunca_contenido_largo(fs):
    fs.write_file("grande.txt", "a" * 50)
    result = fs.read_file("grande.txt", max_chars=10)
    assert result.startswith("a" * 10)
    assert "truncado" in result


@pytest.mark.parametrize("ruta", ["../afuera.txt", "../../etc/passwd", "/etc/passwd"])
def test_rechaza_rutas_fuera_de_la_raiz(fs, ruta):
    with pytest.raises(PathOutsideRootError):
        fs.read_file(ruta)
    with pytest.raises(PathOutsideRootError):
        fs.write_file(ruta, "x")


def test_rechaza_symlink_que_escapa_de_la_raiz(tmp_path):
    root = tmp_path / "proyecto"
    root.mkdir()
    afuera = tmp_path / "secreto.txt"
    afuera.write_text("secreto")
    try:
        os.symlink(afuera, root / "enlace.txt")
    except (OSError, NotImplementedError):
        pytest.skip("El sistema no permite crear symlinks")
    fs = ProjectFilesystem(root)
    with pytest.raises(PathOutsideRootError):
        fs.read_file("enlace.txt")


def test_list_files_recursivo_ignora_git(fs, tmp_path):
    fs.write_file("a.py", "")
    fs.write_file("src/b.py", "")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("x")
    assert fs.list_files() == ["a.py", "src/b.py"]


def test_list_files_no_recursivo_marca_directorios(fs):
    fs.write_file("a.py", "")
    fs.write_file("src/b.py", "")
    assert fs.list_files(recursive=False) == ["a.py", "src/"]


def test_no_se_puede_escribir_en_git(fs, tmp_path):
    (tmp_path / ".git").mkdir()
    with pytest.raises(ToolError):
        fs.write_file(".git/config", "x")


def test_delete_file(fs):
    fs.write_file("tmp.txt", "x")
    fs.delete_file("tmp.txt")
    assert fs.list_files() == []


def test_delete_no_borra_directorios(fs):
    fs.write_file("src/a.py", "")
    with pytest.raises(ToolError):
        fs.delete_file("src")


def test_search_code_encuentra_coincidencias(fs):
    fs.write_file("src/a.py", "import os\ndef foo():\n    pass\n")
    assert fs.search_code(r"def foo") == ["src/a.py:2: def foo():"]


def test_search_code_ignora_binarios(fs, tmp_path):
    (tmp_path / "img.bin").write_bytes(b"\xff\xfe\x00\x01")
    fs.write_file("a.py", "x = 1")
    assert fs.search_code("x") == ["a.py:1: x = 1"]


def test_search_code_regex_invalida(fs):
    with pytest.raises(ToolError):
        fs.search_code("(")
