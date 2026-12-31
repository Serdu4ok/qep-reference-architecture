class ResponseException(Exception):
    """An HTTP call failed — the backend rejected it or was unreachable."""


class NotFoundError(Exception):
    pass


class ValidationException(Exception):
    pass


class FlowStepError(Exception):
    """A workflow step failed on the backend (e.g. a background step
    finished with an error). Carries the step name for diagnostics."""

    def __init__(self, step: str, message: str, entity=None) -> None:
        super().__init__(f"{step} failed: {message}")
        self.step = step
        self.message = message
        # The backend's view at the moment of failure, if known.
        self.entity = entity


class PollTimeoutError(Exception):
    """A background step didn't finish within the polling timeout."""


class PipelineConfigError(ValueError):
    """The caller asked for something the flow can't do — an unknown
    step name, or a stop step that comes before the start step."""


class StepPreconditionError(PipelineConfigError):
    """A step is about to run but the model lacks fields it `requires` —
    usually a `start=` without the earlier steps' output."""

    def __init__(self, step: str, missing: list[str], hint: str = "") -> None:
        message = f"{step} requires {', '.join(missing)}, which are not set"
        super().__init__(f"{message}. {hint}".strip() if hint else message)
        self.step = step
        self.missing = missing


class StepExecutionError(Exception):
    """
    A step failed while running. Carries the step name and the model as
    the earlier steps left it — e.g. its `order_id` — so the caller can
    resume from exactly where it stopped. The original error is
    `__cause__`.
    """

    def __init__(self, step: str, model, cause: BaseException) -> None:
        # Don't repeat "X failed:" when the cause already names the step.
        same_step = isinstance(cause, FlowStepError) and cause.step == step
        self.detail = cause.message if same_step else str(cause)
        super().__init__(f"{step} failed: {self.detail}")
        self.step = step
        self.model = model
        self.cause = cause


class FlowFailedError(ResponseException):
    """SDK side of StepExecutionError: the QEP Service reported a failed
    step. `model` is the partial result as a dict (e.g. its order_id)."""

    def __init__(self, message: str, step: str, model: dict) -> None:
        super().__init__(message)
        self.step = step
        self.model = model
