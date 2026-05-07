import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
import joblib
import os

# 1. Simulate the extraction of features from your Neo4j/Redis engine
# In production, you would query your database for these historical features
print("Generating training data based on Sentinel RC4 features...")
np.random.seed(42)
n_samples = 2000

data = {
    "entity_id": [f"ENT_{i}" for i in range(n_samples)],
    "velocity_60s": np.random.exponential(scale=5, size=n_samples), # Most have low velocity
    "total_volume_60s": np.random.lognormal(mean=8, sigma=1.5, size=n_samples),
    "betweenness_score": np.random.beta(a=0.5, b=5, size=n_samples), # Most are not bridges
    "suspicious_pii_links": np.random.poisson(lam=0.5, size=n_samples),
}

df = pd.DataFrame(data)

# 2. Define the "Ground Truth" (Who is actually a culprit?)
# A culprit usually has high betweenness AND suspicious PII, or extreme velocity
df["is_culprit"] = np.where(
    (df["betweenness_score"] > 0.4) & (df["suspicious_pii_links"] > 1) | 
    (df["velocity_60s"] > 20) |
    (df["suspicious_pii_links"] > 3), 
    1, 0
)

print(f"Dataset created: {df['is_culprit'].sum()} culprits, {len(df) - df['is_culprit'].sum()} benign entities.")

# 3. Train the Random Forest Model
features = ["velocity_60s", "total_volume_60s", "betweenness_score", "suspicious_pii_links"]
X = df[features]
y = df["is_culprit"]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

print("\nTraining Random Forest Model...")
model = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=42)
model.fit(X_train, y_train)

# 4. Evaluate the Model
y_pred = model.predict(X_test)
print("\nModel Performance:")
print(classification_report(y_test, y_pred))

# 5. Save the Model
os.makedirs("core/models", exist_ok=True)
joblib.dump(model, "core/models/sentinel_rf_model.pkl")
print("✅ Predictive Model saved to core/models/sentinel_rf_model.pkl")
