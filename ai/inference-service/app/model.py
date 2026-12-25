from torch import nn


class ForecastGRU(nn.Module):
    """Exact GRU architecture of research SequenceNet(family='GRU')."""

    def __init__(self, hidden: int):
        super().__init__()
        self.rnn = nn.GRU(6, hidden, batch_first=True)
        self.head = nn.Sequential(nn.Dropout(.15), nn.Linear(hidden, 1))

    def forward(self, x):
        sequence, _ = self.rnn(x)
        return self.head(sequence[:, -1])
