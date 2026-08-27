from dataclasses import dataclass
@dataclass(frozen=True)
class LegalActions:
    actions: tuple[str,...]; to_call:int=0; call_amount:int=0; min_raise_to:int|None=None; max_raise_to:int|None=None; all_in_amount:int=0; short_all_in_only:bool=False

