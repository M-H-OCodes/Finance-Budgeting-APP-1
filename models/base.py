"""Abstract base class shared by every model."""
from abc import ABC, abstractmethod


class BaseModel(ABC):
    """Every model can check its own data.

    validate() returns a dict that maps a form field name to a friendly error
    message. An empty dict means the object is valid. Returning field names
    lets the page show each message right under the input it belongs to.
    """

    @abstractmethod
    def validate(self, today=None) -> dict[str, str]:
        """Return {field_name: error_message} for every rule that fails."""

    def is_valid(self, today=None) -> bool:
        """True when validate() finds no problems."""
        return not self.validate(today)
