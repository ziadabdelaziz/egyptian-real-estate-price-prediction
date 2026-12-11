import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


class GroupImputer(BaseEstimator, TransformerMixin):
    def __init__(self, rules, bins=None, min_group=20, add_indicator=True, fill_rest=True):
        self.rules = rules
        self.bins = bins
        self.min_group = min_group
        self.add_indicator = add_indicator
        self.fill_rest = fill_rest

    def _prep(self, X, fit):
        X = X.copy()
        keys = {k for r in self.rules.values() for lv in r["levels"] for k in lv}
        for k in keys:
            if k in X.columns and isinstance(X[k].dtype, pd.CategoricalDtype):
                X[k] = X[k].astype("object")

        for name, (col, q) in (self.bins or {}).items():
            a = pd.to_numeric(X[col], errors="coerce").astype("float64")
            if fit:
                self.edges_[name] = np.unique(np.nanquantile(a, np.linspace(0, 1, q + 1)[1:-1]))
            X[name] = pd.Series(np.digitize(a, self.edges_[name]), index=X.index).astype("float64").where(a.notna())
        return X

    def _mask(self, X, cond):
        if not cond:
            return pd.Series(True, index=X.index)
        col, val = cond
        if isinstance(val, (int, float, np.number)):
            return pd.to_numeric(X[col], errors="coerce").eq(val)
        return X[col].astype(str).eq(str(val))

    def fit(self, X, y=None):
        self.edges_, self.stats_ = {}, {}
        X = self._prep(X, fit=True)
        for col, rule in self.rules.items():
            vals = pd.to_numeric(X[col], errors="coerce")
            known = X[self._mask(X, rule.get("only")) & vals.notna()].copy()
            known[col] = vals.loc[known.index]
            tables = []
            for keys in rule["levels"]:
                g = known.groupby(keys, observed=True)[col]
                med, n = g.median(), g.size()
                tables.append(med[n >= self.min_group])
            glob = float(known[col].median()) if len(known) > 0 else np.nan
            self.stats_[col] = (tables, glob)
        return self

    def transform(self, X):
        X = self._prep(X, fit=False)
        out = X.copy()
        for col, rule in self.rules.items():
            filled = pd.to_numeric(out[col], errors="coerce").astype("float64")

            for f_col, f_val, fill_val in rule.get("fixed", []):
                f_mask = self._mask(out, (f_col, f_val)) & filled.isna()
                filled.loc[f_mask] = float(fill_val)

            sub = self._mask(out, rule.get("only"))
            miss = filled.isna() & sub
            todo = miss.copy()
            tables, glob = self.stats_[col]

            for keys, table in zip(rule["levels"], tables):
                if not todo.any():
                    break
                part = out.loc[todo, keys]
                idx = pd.MultiIndex.from_frame(part) if len(keys) > 1 else pd.Index(part[keys[0]])
                v = pd.Series(table.reindex(idx).to_numpy(), index=part.index)
                ok = v.notna()
                filled.loc[v.index[ok]] = v[ok]
                todo.loc[v.index[ok]] = False

            if self.fill_rest and todo.any():
                filled.loc[todo] = glob

       
            if rule.get("round", False):
                filled.loc[miss] = np.round(filled.loc[miss])

            out[col] = filled
            if self.add_indicator and rule.get("ind", True):
                out[col + "_was_missing"] = miss.astype("float64")

        return out.drop(columns=list(self.bins or {}))


RULES = {
    "Latitude":          {"levels": [["City", "place_name"], ["City", "district_name"], ["City"]]},
    "Longitude":         {"levels": [["City", "place_name"], ["City", "district_name"], ["City"]], "ind": False},
    "Bedrooms":          {"levels": [["Property_Type", "area_bin", "City"], ["Property_Type", "area_bin"], ["Property_Type"]], "round": True},
    "Bathrooms":         {"levels": [["Bedrooms", "area_bin"], ["Bedrooms"]], "round": True},
    "installment_years": {
        "levels": [["Completion_Status", "City"], ["Completion_Status"]],
        "only": ("payment_state", "installment"),
        "fixed": [("payment_state", "cash", 0.0)],
    },
    "down_payment_pct": {
        "levels": [["Completion_Status", "City"], ["Completion_Status"]],
        "only": ("payment_state", "installment"),
        "fixed": [("payment_state", "cash", 100.0)],
    },
}

BINS = {"area_bin": ("Area", 5)}