"""V3 evaluation follows the actual device of the experimental model."""
from .sapiens_cpu import CPUModel
from .sapiens_v3_device import check_device


class V3Model(CPUModel):
    def place_for_evaluation(self, device):
        device=check_device(self.torch,device)
        self.model.to(device).eval()
        return device

    def _place_inputs(self,inputs):
        # Never rely on requested device or silently move the model.
        devices={str(p.device) for p in self.model.parameters()}
        if len(devices)!=1 or next(iter(devices)) not in ("cpu","cuda:0"):
            raise RuntimeError("Unexpected or mixed model placement")
        return inputs.to(next(iter(devices)))
