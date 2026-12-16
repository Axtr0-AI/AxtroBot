"""CPU-only, fixed champion. No pickle, PyTorch or training process required."""
from pathlib import Path
import numpy as np
import config

class Brain:
    def __init__(self):
        self.steps = config.STEPS
        self.layers = None
        self._rng = np.random.default_rng()

    @property
    def loaded(self):
        return self.layers is not None

    def load_best(self):
        with np.load(Path(__file__).with_name("AxtroBot.npz"), allow_pickle=False) as data:
            layers = [(data[f"w{i}"],data[f"b{i}"]) for i in range(5)]
        widths = [92, 1024, 1024, 512, 512, 90]
        for i, (w, b) in enumerate(layers):
            if w.shape != (widths[i], widths[i+1]) or b.shape != (widths[i+1],):
                raise ValueError("Incomplete AxtroBot weights. Please extract the entire ZIP again.")
        self.layers = layers
        return True

    def probabilities(self, obs) -> np.ndarray:
        x = np.atleast_2d(np.asarray(obs, dtype=np.float32))
        for i, (weights, biases) in enumerate(self.layers):
            x = x @ weights + biases
            if i < len(self.layers) - 1:
                np.maximum(x, 0.0, out=x)  # ReLU
        x -= x.max(axis=-1, keepdims=True)  # softmax
        np.exp(x, out=x)
        x /= x.sum(axis=-1, keepdims=True)
        return x

    def act(self, obs, deterministic=None) -> np.ndarray:
        """obs: one observation or a batch of them. Returns one action index per observation."""
        if deterministic is None:
            deterministic = config.DETERMINISTIC
        probs = self.probabilities(obs)
        if deterministic:
            return probs.argmax(axis=-1)
        cumulative = probs.cumsum(axis=-1)
        rolls = self._rng.random((probs.shape[0], 1), dtype=np.float32) * cumulative[:, -1:]
        return np.minimum((cumulative < rolls).sum(axis=-1), probs.shape[1] - 1)
