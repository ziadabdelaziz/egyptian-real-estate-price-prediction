import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


class FeatureAligner(BaseEstimator, TransformerMixin):
    def __init__(self, num_fill=np.nan, cat_fill=np.nan, cat_replacements=None):
        self.num_fill = num_fill
        self.cat_fill = cat_fill
        self.cat_replacements = cat_replacements

    def fit(self, X, y=None):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("FeatureAligner requires a Pandas DataFrame during 'fit'.")

        self.reference_columns_ = X.columns.tolist()
        self.num_cols_ = [
            col for col in self.reference_columns_
            if pd.api.types.is_numeric_dtype(X[col].dtype)
            and not pd.api.types.is_bool_dtype(X[col].dtype)
        ]
        self.cat_cols_ = [
            col for col in self.reference_columns_
            if col not in self.num_cols_
        ]
        return self

    def transform(self, X):
        
        if isinstance(X, np.ndarray):
            if X.shape[1] != len(self.reference_columns_):
                raise ValueError(f"Expected {len(self.reference_columns_)} columns, got {X.shape[1]}")
            X_aligned = pd.DataFrame(X, columns=self.reference_columns_)
        elif isinstance(X, dict):
            X_aligned = pd.DataFrame([X])
        elif isinstance(X, list):
            X_aligned = pd.DataFrame(X)
        else:
            X_aligned = X.copy()

        
        extra_cols = [c for c in X_aligned.columns if c not in self.reference_columns_]
        if extra_cols:
            X_aligned = X_aligned.drop(columns=extra_cols)

        for col in self.reference_columns_:
            if col not in X_aligned.columns:
                X_aligned[col] = self.num_fill if col in self.num_cols_ else self.cat_fill

        
        X_aligned = X_aligned[self.reference_columns_]

       
        for col in self.num_cols_:
            X_aligned[col] = pd.to_numeric(X_aligned[col], errors="coerce").astype("float64")

        
        for col in self.cat_cols_:
            s = X_aligned[col].astype("object")
            mask = s.notna()
            cleaned = s.loc[mask].astype(str).str.strip()
            cleaned = cleaned.replace({"": np.nan, "nan": np.nan, "None": np.nan, "null": np.nan})
            if self.cat_replacements and col in self.cat_replacements:
                cleaned = cleaned.replace(self.cat_replacements[col])
            s.loc[mask] = cleaned
            X_aligned[col] = s.where(s.notna(), np.nan)

        return X_aligned