from pydantic import BaseModel, Field, field_validator


class Item(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    qty: int = Field(gt=0, le=100000)
    unit_cost: int = Field(ge=0, le=10_000_000)  # whole rupees


class Beneficiary(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str
    village: str = Field(min_length=2, max_length=80)

    @field_validator("phone")
    @classmethod
    def ten_digits(cls, v: str) -> str:
        digits = "".join(c for c in v if c.isdigit())
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if len(digits) != 10:
            raise ValueError("Phone must be a 10-digit mobile number")
        return digits


class NeedIn(BaseModel):
    title: str = Field(min_length=4, max_length=120)
    description: str = Field(default="", max_length=2000)
    beneficiary: Beneficiary
    items: list[Item] = Field(min_length=1)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
