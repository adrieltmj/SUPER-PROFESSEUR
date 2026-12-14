"""Optional local device placement smoke test; no checkpoint download."""
import pytest

@pytest.mark.parametrize("device", ["cpu", "cuda"])
def test_adapter_placement_and_gradient(device):
    torch = pytest.importorskip("torch")
    if device == "cuda" and not torch.cuda.is_available():
        pytest.skip("CUDA unavailable")
    from super_professeur.sapiens_training import attach
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.q_proj = torch.nn.Linear(16, 16)
            self.v_proj = torch.nn.Linear(16, 16)
        def forward(self, x):
            return self.q_proj(x) + self.v_proj(x)
    model = Tiny().to(device)
    adapters = attach(model, torch)
    assert len(adapters) == 4
    assert all(p.device.type == device for p in adapters.values())
    frozen = [p for p in model.parameters() if not p.requires_grad]
    before = [p.detach().clone() for p in frozen]
    opt = torch.optim.AdamW(adapters.values(), lr=0.01)
    loss = model(torch.ones(2, 16, device=device)).square().mean()
    loss.backward()
    opt.step()
    assert all(torch.equal(x, y) for x, y in zip(before, frozen))
    assert any(torch.count_nonzero(p).item() for n, p in adapters.items() if n.endswith(".b"))
