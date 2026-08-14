"""
LSTM-based risk prediction model for the Smart Industrial Worker Safety
Hazard Detection System.

Stage 1 (this script): train on synthetic sequences so the pipeline works
end to end immediately. Stage 2 (later): once real detections + sensor
readings are flowing from the backend, export them in the same shape and
retrain / fine-tune on real data, blended with synthetic data if real
volume is still thin. State this data strategy plainly in the report --
it's a normal and expected approach for a prototype.

Feature order per time-step (must match what the backend sends later):
    [gas_level, temperature, humidity,
     no_helmet_count, no_vest_count,
     proximity_violation_count, fall_detected]

Raw features are normalized inside normalize_features() before the LSTM
(gas/1000, temp/50, humidity/100) so scale doesn't collapse learning.

Install: pip install torch numpy scikit-learn
"""

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from sklearn.model_selection import train_test_split

# ---------------- Config ----------------
SEQ_LEN = 10
N_FEATURES = 7
HIDDEN_SIZE = 32
NUM_LAYERS = 2
BATCH_SIZE = 32
EPOCHS = 40
LEARNING_RATE = 1e-3
N_SYNTHETIC_SAMPLES = 4000
# -----------------------------------------


def normalize_features(sequence: np.ndarray) -> np.ndarray:
    """sequence: (SEQ_LEN, 7) raw sensor/detection values → scaled for LSTM."""
    x = sequence.astype(np.float32).copy()
    x[:, 0] = x[:, 0] / 1000.0   # gas_raw
    x[:, 1] = x[:, 1] / 50.0     # temperature C
    x[:, 2] = x[:, 2] / 100.0    # humidity %
    return x


def generate_synthetic_sequence():
    """Synthetic (sequence, risk_label) with clear safe vs hazardous modes."""
    mode = np.random.choice(
        ["safe", "gas", "violations", "fall", "combined"],
        p=[0.35, 0.2, 0.2, 0.1, 0.15],
    )

    if mode == "safe":
        gas = np.clip(np.cumsum(np.random.normal(0, 3, SEQ_LEN)) + 280, 200, 450)
        temp = np.clip(np.random.normal(27, 1.5, SEQ_LEN), 20, 35)
        no_helmet = np.random.poisson(0.05, SEQ_LEN)
        no_vest = np.random.poisson(0.05, SEQ_LEN)
        proximity = np.random.poisson(0.02, SEQ_LEN)
        fall = np.zeros(SEQ_LEN)
    elif mode == "gas":
        gas = np.linspace(350, np.random.uniform(700, 980), SEQ_LEN)
        temp = np.linspace(30, np.random.uniform(40, 48), SEQ_LEN)
        no_helmet = np.random.poisson(0.1, SEQ_LEN)
        no_vest = np.random.poisson(0.1, SEQ_LEN)
        proximity = np.random.poisson(0.05, SEQ_LEN)
        fall = np.zeros(SEQ_LEN)
    elif mode == "violations":
        gas = np.clip(np.random.normal(320, 20, SEQ_LEN), 200, 500)
        temp = np.clip(np.random.normal(28, 2, SEQ_LEN), 20, 40)
        no_helmet = np.random.poisson(1.5, SEQ_LEN)
        no_vest = np.random.poisson(1.2, SEQ_LEN)
        proximity = np.random.poisson(0.8, SEQ_LEN)
        fall = np.zeros(SEQ_LEN)
    elif mode == "fall":
        gas = np.clip(np.random.normal(320, 20, SEQ_LEN), 200, 500)
        temp = np.clip(np.random.normal(28, 2, SEQ_LEN), 20, 40)
        no_helmet = np.random.poisson(0.3, SEQ_LEN)
        no_vest = np.random.poisson(0.3, SEQ_LEN)
        proximity = np.random.poisson(0.1, SEQ_LEN)
        fall = np.zeros(SEQ_LEN)
        fall[-1] = 1.0
    else:
        gas = np.linspace(400, np.random.uniform(750, 950), SEQ_LEN)
        temp = np.linspace(32, np.random.uniform(42, 48), SEQ_LEN)
        no_helmet = np.random.poisson(1.0, SEQ_LEN)
        no_vest = np.random.poisson(0.8, SEQ_LEN)
        proximity = np.random.poisson(0.5, SEQ_LEN)
        fall = (np.random.rand(SEQ_LEN) < 0.15).astype(float)

    humidity = np.clip(np.random.normal(55, 5, SEQ_LEN), 20, 90)
    sequence = np.stack([gas, temp, humidity, no_helmet, no_vest, proximity, fall], axis=1)

    gas_risk = np.clip((gas[-1] - 300) / 650, 0, 1)
    violation_risk = np.clip((no_helmet.sum() + no_vest.sum() + proximity.sum() * 1.5) / 12, 0, 1)
    fall_risk = 1.0 if fall.sum() > 0 else 0.0
    temp_risk = np.clip((temp[-1] - 35) / 12, 0, 1)

    risk = 0.4 * gas_risk + 0.3 * violation_risk + 0.2 * fall_risk + 0.1 * temp_risk
    risk = float(np.clip(risk + np.random.normal(0, 0.03), 0, 1))
    return sequence.astype(np.float32), np.float32(risk)


class RiskSequenceDataset(Dataset):
    def __init__(self, sequences, labels):
        self.sequences = sequences
        self.labels = labels

    def __len__(self):
        return len(self.sequences)

    def __getitem__(self, idx):
        return torch.tensor(self.sequences[idx]), torch.tensor(self.labels[idx])


class RiskLSTM(nn.Module):
    def __init__(self, input_size=N_FEATURES, hidden_size=HIDDEN_SIZE, num_layers=NUM_LAYERS):
        super().__init__()
        self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True, dropout=0.2)
        self.fc = nn.Sequential(
            nn.Linear(hidden_size, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
            nn.Sigmoid(),
        )

    def forward(self, x):
        out, _ = self.lstm(x)
        return self.fc(out[:, -1, :]).squeeze(-1)


def build_dataset():
    sequences, labels = [], []
    for _ in range(N_SYNTHETIC_SAMPLES):
        seq, label = generate_synthetic_sequence()
        sequences.append(normalize_features(seq))
        labels.append(label)
    return np.array(sequences), np.array(labels)


def train():
    X, y = build_dataset()
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.15, random_state=42)

    train_loader = DataLoader(RiskSequenceDataset(X_train, y_train), batch_size=BATCH_SIZE, shuffle=True)
    val_loader = DataLoader(RiskSequenceDataset(X_val, y_val), batch_size=BATCH_SIZE)

    model = RiskLSTM()
    criterion = nn.MSELoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)

    for epoch in range(1, EPOCHS + 1):
        model.train()
        train_loss = 0.0
        for seqs, labels in train_loader:
            optimizer.zero_grad()
            preds = model(seqs)
            loss = criterion(preds, labels)
            loss.backward()
            optimizer.step()
            train_loss += loss.item() * seqs.size(0)
        train_loss /= len(train_loader.dataset)

        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for seqs, labels in val_loader:
                val_loss += criterion(model(seqs), labels).item() * seqs.size(0)
        val_loss /= len(val_loader.dataset)
        print(f"Epoch {epoch:02d}/{EPOCHS} | train_loss={train_loss:.4f} | val_loss={val_loss:.4f}")

    torch.save(model.state_dict(), "risk_lstm.pt")
    print("Saved model to risk_lstm.pt")
    return model


def predict_risk(model, recent_sequence: np.ndarray) -> float:
    """RAW (SEQ_LEN, 7) features in; normalized inside before inference."""
    model.eval()
    with torch.no_grad():
        x = torch.tensor(normalize_features(recent_sequence), dtype=torch.float32).unsqueeze(0)
        return model(x).item()


if __name__ == "__main__":
    trained_model = train()
    sample_seq, sample_label = generate_synthetic_sequence()
    predicted = predict_risk(trained_model, sample_seq)
    print(f"\nSanity check -- synthetic label: {sample_label:.3f}, model prediction: {predicted:.3f}")
    safe = np.tile([300, 28, 55, 0, 0, 0, 0], (SEQ_LEN, 1)).astype(np.float32)
    hot = np.tile([900, 45, 55, 3, 3, 2, 1], (SEQ_LEN, 1)).astype(np.float32)
    print(f"Safe probe  : {predict_risk(trained_model, safe):.3f}")
    print(f"Hazard probe: {predict_risk(trained_model, hot):.3f}")
