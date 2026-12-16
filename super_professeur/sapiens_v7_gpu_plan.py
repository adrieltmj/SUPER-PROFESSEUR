"""Read-only accelerator planning; neither runtime selection nor GPU allocation."""
from .sapiens_resources import CPU_PARAMETERS, estimate


def gpu_preflight(model, inventory, weight_bits=16):
    if model not in CPU_PARAMETERS:
        raise ValueError('Unknown model profile')
    if not isinstance(inventory, list) or len(inventory) > 64:
        raise ValueError('Invalid GPU inventory')
    e = estimate(CPU_PARAMETERS[model], weight_bits, 512*1024**2)
    cards = []
    for i, card in enumerate(inventory):
        if not isinstance(card, dict):
            raise ValueError('Invalid GPU record')
        available = card.get('vram_available_bytes')
        total = card.get('vram_total_bytes')
        if (type(available) is not int or type(total) is not int
                or not 0 <= available <= total <= 2**50):
            available = None
        fits = available is not None and e['working_bytes']*4 <= available*3
        cards.append({'index': i, 'available_vram': available,
                      'memory_estimate_fits': fits,
                      'status': 'unknown_memory' if available is None else 'estimate_fits' if fits else 'insufficient_estimated_memory'})
    candidates = [c['index'] for c in cards if c['memory_estimate_fits']]
    return {'model': model, 'weight_bits': weight_bits, 'estimate': e, 'cards': cards,
            'memory_candidates': candidates, 'selected_device': None,
            'vram_pooled': False, 'gpu_runtime_enabled': False,
            'hardware_qualified': False, 'remote_execution_authorized': False,
            'automatic_spend': False}
