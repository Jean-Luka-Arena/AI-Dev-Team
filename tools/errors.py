class ToolError(Exception):
    """Error esperable al usar una herramienta (archivo inexistente, ruta inválida, etc.).

    Los agentes reciben el mensaje como texto para poder corregir su acción.
    """


class PathOutsideRootError(ToolError):
    """La ruta solicitada se sale de la raíz del proyecto."""


class ApprovalRequiredError(ToolError):
    """El comando es potencialmente destructivo y el usuario no lo aprobó."""
