from pathlib import Path
import pandas as pd

# Change this value to adjust the number of neighbors.
k = 10

# Locate the data folder next to this Python file.
project_folder = Path(__file__).resolve().parent
data_folder = project_folder / "data"

# Read the CSV files into pandas DataFrames.
train = pd.read_csv(data_folder / "game_ratings_train.csv")
test = pd.read_csv(data_folder / "game_ratings_test.csv")
target_names = pd.read_csv(data_folder / "game_ratings_target_names.csv")

print("Training data shape:", train.shape)
print("Test data shape:", test.shape)

print("\nFirst five training rows:")
print(train.head().to_string(index=False))

print("\nTarget names:")
print(target_names.to_string(index=False))

# Separate the input features from the correct answers.
X_train = train.drop(columns=["title", "Target"])
y_train = train["Target"]

X_test = test.drop(columns=["title", "Target"])
y_test = test["Target"]

print("\nTraining features shape:", X_train.shape)
print("Training targets shape:", y_train.shape)
print("Test features shape:", X_test.shape)
print("Test targets shape:", y_test.shape)

print("\nMissing values in training data:", train.isna().sum().sum())
print("Missing values in test data:", test.isna().sum().sum())

#-------------------------------------------------------------------

from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import accuracy_score, confusion_matrix

# Create a model that uses the five nearest training examples.
model = KNeighborsClassifier(n_neighbors=k)

# Train using the training features and their correct labels.
model.fit(X_train, y_train)

# Predict without providing the test labels.
predictions = model.predict(X_test)

# Compare predictions with the actual test labels.
accuracy = accuracy_score(y_test, predictions)
correct = (predictions == y_test.to_numpy()).sum()

print("\nCorrect predictions:", correct)
print("Total predictions:", len(predictions))
print(f"Test accuracy: {accuracy:.2%}")

print("\nConfusion matrix (class order: 1, 2, 3, 4):")
print(confusion_matrix(y_test, predictions, labels=[1, 2, 3, 4]))

# Translate numeric class codes into target names.
name_mapping = target_names.set_index("target_class")["target_name"]
prediction_names = pd.Series(predictions).map(name_mapping)

if prediction_names.isna().any():
    raise ValueError("Some predictions could not be matched to target names.")

# Keep the original test order and the two requested columns.
results = pd.DataFrame({
    "title": test["title"].to_numpy(),
    "prediction": prediction_names.to_numpy()
})

output_folder = project_folder / "outputs"
output_folder.mkdir(exist_ok=True)

output_path = output_folder / "game_ratings_predictions.xlsx"
results.to_excel(output_path, index=False)

print("\nFirst five predictions:")
print(results.head().to_string(index=False))
print("\nExcel saved to:", output_path)

#---------------------——————————————--------————————————----------——————-----————---

import matplotlib.pyplot as plt
import seaborn as sns

# Keep the class codes and names in the same order.
class_codes = [1, 2, 3, 4]
class_names = target_names.set_index("target_class").loc[
    class_codes, "target_name"
].tolist()

# Count predictions for each actual/predicted class combination.
cm = confusion_matrix(
    y_test,
    predictions,
    labels=class_codes
)

# Draw the confusion matrix.
plt.figure(figsize=(9, 7))

sns.heatmap(
    cm,
    annot=True,
    fmt="d",
    cmap="Blues",
    xticklabels=class_names,
    yticklabels=class_names
)

plt.xlabel("Predicted rating")
plt.ylabel("Actual rating")
plt.title(f"KNN Confusion Matrix (k={k}, Accuracy={accuracy:.2%})")
plt.xticks(rotation=25, ha="right")
plt.yticks(rotation=0)
plt.tight_layout()

# Save before displaying the chart.
chart_path = output_folder / "confusion_matrix.png"
plt.savefig(chart_path, dpi=200)
print("\nConfusion matrix saved to:", chart_path)

plt.show()
plt.close()


#——————————————————————————————————————————————————————————————————————————————————

# Build a table for inspecting prediction errors.
error_review = pd.DataFrame({
    "title": test["title"].to_numpy(),
    "actual": test["Target"].map(name_mapping).to_numpy(),
    "prediction": prediction_names.to_numpy()
})

# Keep only rows where the prediction differs from the actual rating.
errors = error_review[
    error_review["actual"] != error_review["prediction"]
]

print("\nNumber of incorrect predictions:", len(errors))
print("\nFirst 10 incorrect predictions:")
print(errors.head(10).to_string(index=False))
