import pytest

from agents.base import Agent
from llm.base import LLMError
from llm.fake import FakeLLM, call, say, use
from tools.filesystem import ProjectFilesystem
from tools.registry import default_registry
from tools.terminal import CommandRunner


def make_agent(tmp_path, llm, max_steps=5, tool_names=None):
    registry = default_registry(ProjectFilesystem(tmp_path), CommandRunner(tmp_path))
    if tool_names:
        registry = registry.subset(tool_names)
    return Agent("developer", "Sos un developer.", llm, registry, max_steps=max_steps)


def test_agente_usa_herramienta_y_termina(tmp_path):
    llm = FakeLLM(
        [
            use(call("write_file", path="hola.py", content="print('hola')")),
            say("Listo, creé hola.py"),
        ]
    )
    result = make_agent(tmp_path, llm).run("Creá hola.py")

    assert result.completed
    assert result.output == "Listo, creé hola.py"
    assert result.steps == 2
    assert (tmp_path / "hola.py").read_text() == "print('hola')"
    assert [r.name for r in result.tool_calls] == ["write_file"]


def test_el_llm_recibe_el_resultado_de_la_herramienta(tmp_path):
    (tmp_path / "a.py").write_text("x = 1")
    llm = FakeLLM([use(call("list_files")), say("ok")])
    make_agent(tmp_path, llm).run("Mirá el proyecto")

    ultimo = llm.calls[1][
        -1
    ]  # segunda llamada al LLM: el último mensaje es el resultado
    assert ultimo.role == "tool"
    assert "a.py" in ultimo.content


def test_error_de_herramienta_llega_al_llm_y_el_agente_continua(tmp_path):
    llm = FakeLLM(
        [use(call("read_file", path="no_existe.txt")), say("Ese archivo no existe")]
    )
    result = make_agent(tmp_path, llm).run("Leé no_existe.txt")

    assert result.completed
    assert result.tool_calls[0].is_error
    assert llm.calls[1][-1].is_error
    assert "no existe" in llm.calls[1][-1].content


def test_max_steps_evita_loops_infinitos(tmp_path):
    llm = FakeLLM([use(call("list_files"))] * 10)
    result = make_agent(tmp_path, llm, max_steps=3).run("Tarea sin fin")

    assert not result.completed
    assert result.finished_reason == "max_steps"
    assert result.steps == 3
    assert len(llm.calls) == 3


def test_el_agente_solo_ve_sus_herramientas(tmp_path):
    llm = FakeLLM([say("ok")])
    make_agent(tmp_path, llm, tool_names=["read_file", "list_files"]).run("Hola")

    assert [t.name for t in llm.last_tools] == ["read_file", "list_files"]
    assert llm.last_system == "Sos un developer."


def test_error_del_llm_se_propaga(tmp_path):
    llm = FakeLLM([use(call("list_files"))])  # la segunda llamada no tiene respuesta
    with pytest.raises(LLMError):
        make_agent(tmp_path, llm).run("Tarea")
