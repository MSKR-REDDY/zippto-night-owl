
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from sklearn.decomposition import PCA

INPUT_FILE = "outputs/advanced_customer_rfm.csv"
OUTPUT_DIR = "outputs"

os.makedirs(OUTPUT_DIR, exist_ok=True)

print("=" * 65)
print("ZIPPTO NIGHT OWL - MACHINE LEARNING CUSTOMER SEGMENTATION")
print("=" * 65)

# 1. Load customer RFM data
df = pd.read_csv(INPUT_FILE)

required_columns = [
    "customer_id",
    "recency_days",
    "frequency",
    "monetary_value"
]

missing = [col for col in required_columns if col not in df.columns]

if missing:
    raise ValueError(f"Missing required columns: {missing}")

df = df[required_columns].copy()

# 2. Clean numerical features
feature_columns = [
    "recency_days",
    "frequency",
    "monetary_value"
]

for col in feature_columns:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df.replace([np.inf, -np.inf], np.nan)
df = df.dropna(subset=required_columns)

if (df[feature_columns] < 0).any().any():
    raise ValueError("RFM features contain negative values.")

if len(df) < 7:
    raise ValueError("Not enough customers for clustering.")

print(f"\nCustomers used: {len(df):,}")

# 3. Log transformation to reduce skew
X_log = np.log1p(df[feature_columns])

# 4. Standardise features
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X_log)

# 5. Compare K-Means models
results = []

for k in range(2, 7):

    model = KMeans(
        n_clusters=k,
        random_state=42,
        n_init=20
    )

    labels = model.fit_predict(X_scaled)

    score = silhouette_score(
        X_scaled,
        labels,
        sample_size=min(10000, len(df)),
        random_state=42
    )

    results.append({
        "clusters": k,
        "silhouette_score": score,
        "inertia": model.inertia_
    })

    print(f"K={k} | Silhouette score: {score:.4f}")

metrics = pd.DataFrame(results)

metrics.to_csv(
    os.path.join(
        OUTPUT_DIR,
        "customer_clustering_model_metrics.csv"
    ),
    index=False
)

# 6. Select the model with the highest silhouette score
best_k = int(
    metrics.loc[
        metrics["silhouette_score"].idxmax(),
        "clusters"
    ]
)

print(f"\nSelected number of clusters: {best_k}")

final_model = KMeans(
    n_clusters=best_k,
    random_state=42,
    n_init=20
)

df["cluster"] = final_model.fit_predict(X_scaled)

# 7. Generate cluster profiles
profile = (
    df.groupby("cluster")
    .agg(
        customers=("customer_id", "count"),
        avg_recency_days=("recency_days", "mean"),
        avg_orders=("frequency", "mean"),
        avg_spend=("monetary_value", "mean"),
        median_spend=("monetary_value", "median")
    )
    .round(2)
    .reset_index()
)

profile["customer_percentage"] = (
    profile["customers"] / len(df) * 100
).round(2)

profile = profile.sort_values(
    "customers",
    ascending=False
)

# 8. Save customer-level cluster assignments
df.to_csv(
    os.path.join(
        OUTPUT_DIR,
        "customer_ml_segments.csv"
    ),
    index=False
)

# 9. Save cluster profiles
profile.to_csv(
    os.path.join(
        OUTPUT_DIR,
        "customer_ml_cluster_profiles.csv"
    ),
    index=False
)

# 10. Create model evaluation chart
plt.figure(figsize=(9, 5))

plt.plot(
    metrics["clusters"],
    metrics["silhouette_score"],
    marker="o"
)

plt.title("K-Means Model Comparison")
plt.xlabel("Number of Clusters")
plt.ylabel("Silhouette Score")
plt.xticks(range(2, 7))
plt.grid(True)
plt.tight_layout()

plt.savefig(
    os.path.join(
        OUTPUT_DIR,
        "customer_clustering_evaluation.png"
    ),
    dpi=150
)

plt.close()

# 11. Create PCA visualisation
pca = PCA(n_components=2, random_state=42)
pca_data = pca.fit_transform(X_scaled)

plt.figure(figsize=(9, 6))

scatter = plt.scatter(
    pca_data[:, 0],
    pca_data[:, 1],
    c=df["cluster"],
    s=8,
    alpha=0.6
)

plt.title("Customer Segments - K-Means PCA View")
plt.xlabel("Principal Component 1")
plt.ylabel("Principal Component 2")

plt.colorbar(
    scatter,
    label="Cluster"
)

plt.tight_layout()

plt.savefig(
    os.path.join(
        OUTPUT_DIR,
        "customer_clustering_pca.png"
    ),
    dpi=150
)

plt.close()

# 12. Display results
print("\n" + "=" * 65)
print("CUSTOMER CLUSTER PROFILES")
print("=" * 65)

print(profile.to_string(index=False))

print("\n" + "=" * 65)
print("MODEL EVALUATION")
print("=" * 65)

print(metrics.round(4).to_string(index=False))

print("\nOUTPUT FILES CREATED:")
print("1. customer_ml_segments.csv")
print("2. customer_ml_cluster_profiles.csv")
print("3. customer_clustering_model_metrics.csv")
print("4. customer_clustering_evaluation.png")
print("5. customer_clustering_pca.png")

print("\nCUSTOMER SEGMENTATION COMPLETED SUCCESSFULLY!")
