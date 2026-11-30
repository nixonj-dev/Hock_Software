import matplotlib.pyplot as plt
import pandas as pd
from sklearn.datasets import load_iris

# Load Iris dataset
iris = load_iris()

# Create DataFrame
df = pd.DataFrame(iris.data, columns=iris.feature_names)

# Add species
df["species"] = iris.target

# 1. Histogram
df[iris.feature_names].hist()
plt.show()

# 2. Scatter Plot
plt.scatter(
    df["sepal length (cm)"],
    df["sepal width (cm)"]
)
plt.xlabel("Sepal Length")
plt.ylabel("Sepal Width")
plt.title("Sepal Length vs Sepal Width")
plt.show()

# 3. Box Plot
df.boxplot(column="sepal length (cm)", by="species")
plt.show()