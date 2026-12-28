"""The bot's brain on the CPU. It never changes: nothing in here learns."""
from pathlib import Path

import numpy as np

import config

WIDTHS = [92, 1024, 1024, 512, 512, 90]


class Brain:
    def __init__(self):
        self.steps = config.STEPS
        self.layers = None

    @property
    def loaded(self):
        return self.layers is not None

    def load_best(self):
        """policy.bin: the number of layers, then for each layer its two sizes, its weights and its biases."""
        data = (Path(__file__).parent / "ahead" / "policy.bin").read_bytes()
        at, layers = 4, []
        for _ in range(int(np.frombuffer(data, np.int32, 1)[0])):
            into, out = (int(n) for n in np.frombuffer(data, np.int32, 2, at))
            weights = np.frombuffer(data, np.float32, into * out, at + 8).reshape(out, into)
            biases = np.frombuffer(data, np.float32, out, at + 8 + 4 * into * out)
            layers.append((np.ascontiguousarray(weights.T), biases.copy()))
            at += 8 + 4 * (into * out + out)
        if at != len(data) or [layers[0][0].shape[0]] + [b.shape[0] for _, b in layers] != WIDTHS:
            raise ValueError("The brain file is incomplete. Please extract the entire ZIP again.")
        self.layers = layers

    def act(self, obs):
        """The favourite move (0-89) for each row of what the bot sees."""
        x = np.atleast_2d(np.asarray(obs, dtype=np.float32))
        for i, (weights, biases) in enumerate(self.layers):
            x = x @ weights + biases
            if i < len(self.layers) - 1:
                np.maximum(x, 0.0, out=x)
        return x.argmax(axis=-1)
