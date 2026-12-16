from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(min_length=1)]
"""Text that may not be blank."""


class Model(BaseModel):
    """Base for everything stored in a data repository.

    Fields are only optional (`| None`) when having no value means something that
    an empty value of the same type cannot express.
    """

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False,
        validate_assignment=True,
        use_attribute_docstrings=True,
    )

    @model_validator(mode="before")
    @classmethod
    def _ignore_keys_without_value(cls, data: object) -> object:
        """Treat a YAML key without a value, such as `relevant:`, as absent.

        This keeps None out of the models. Unknown keys stay, to be reported.
        """
        if not isinstance(data, dict):
            return data
        return {
            key: value
            for key, value in data.items()
            if value is not None or key not in cls.__pydantic_fields__
        }
