"""CPU admission integrated into the verified local model-store backend."""
from copy import deepcopy
from logos_neural_store import StoreNeuralBackend
from logos_resource_runtime import admission, hardware
from logos_supreme_neural import SYSTEM


class AdaptiveNeuralBackend(StoreNeuralBackend):
    """Trusted caller supplies exact template-aware token counting and KV layout.

    Hardware sampling must describe the actual local service, not a remote host.
    No GPU offload, automatic truncation, model download or qualification.
    """
    def __init__(self, *args, count_prompt, kv_bytes_per_token, max_context,
                 measure=hardware, **kwargs):
        if (not callable(count_prompt) or not callable(measure)
                or type(kv_bytes_per_token) is not int or not 1 <= kv_bytes_per_token <= 64*1024**2
                or type(max_context) is not int or not 1024 <= max_context <= 131072):
            raise ValueError('invalid tokenizer or resource configuration')
        super().__init__(*args, **kwargs)
        self._count_prompt, self._measure = count_prompt, measure
        self._kv, self._max_context = kv_bytes_per_token, max_context
        self._plan, self._expected_prompt = None, None

    def _generation_options(self, text):
        self._plan, self._expected_prompt = None, None
        tokens = self._count_prompt(text, SYSTEM, self._model)
        resources = self._measure()
        plan = admission(self._identity[2], self._kv, tokens, self._limit,
                         available_ram_bytes=resources['available_ram_bytes'],
                         cpu_threads=resources['cpu_threads'])
        self._plan = plan
        if not plan['admitted_estimate'] or plan['context_tokens'] > self._max_context:
            raise ValueError('insufficient memory or model context; generation refused')
        self._expected_prompt = tokens
        return dict(plan['options'])

    def _check_generation(self, result, options):
        actual = result.get('prompt_eval_count')
        if type(actual) is not int or actual != self._expected_prompt:
            raise ValueError('server prompt count differs from trusted tokenizer')
        if actual + result['eval_count'] > options['num_ctx']:
            raise ValueError('server exceeded admitted context')

    def status(self):
        return {**super().status(), 'resource_plan': deepcopy(self._plan),
                'actual_memory_verified': False, 'gpu_accelerated': False}
