import re
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin, clone


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


class DomainFeatureEngineer(BaseEstimator, TransformerMixin):
    def __init__(self, min_hub_share=0.01, max_hubs=15, min_city_coords=20):
        """
        min_hub_share: أقل نسبة إعلانات عشان المدينة تدخل كمَركَز مسافة مستقل (0.01 = 1% من Train).
        max_hubs: سقف لعدد المدن المرجعية عشان الأعمدة ما تزيدش بزيادة وتضر الـ Linear.
        min_city_coords: أقل عدد إعلانات عشان نحسب مركز المدينة الخاص بـ dist_own_city_km.
        """
        self.min_hub_share = min_hub_share
        self.max_hubs = max_hubs
        self.min_city_coords = min_city_coords

    def fit(self, X, y=None):
        area = pd.to_numeric(X["Area"], errors="coerce")
        lat = pd.to_numeric(X["Latitude"], errors="coerce")
        lon = pd.to_numeric(X["Longitude"], errors="coerce")
        city = X["City"].astype("object")
        place = X["place_name"].astype("object")
        dev = X["developer_name"].astype("object")

        place_key = city.fillna("Unknown").astype(str) + " | " + place.fillna("Unknown").astype(str)

        # 1) إحصاءات المساحة والتكرار على Train فقط
        self.global_area_med_ = float(area.median())
        self.place_counts_ = place_key.value_counts().to_dict()
        self.dev_counts_ = dev.value_counts().to_dict()
        self.place_area_med_ = (
            pd.DataFrame({"pk": place_key, "a": area})
            .groupby("pk")["a"]
            .median()
            .to_dict()
        )

        # 2) حساب مراكز كل المدن أوتوماتيك من إحداثيات Train
        valid = pd.DataFrame({"city": city, "lat": lat, "lon": lon}).dropna()
        self.global_lat_med_ = float(valid["lat"].median())
        self.global_lon_med_ = float(valid["lon"].median())
        self.lon_km_per_deg_ = float(111.32 * np.cos(np.deg2rad(self.global_lat_med_)))

        city_stats = (
            valid.groupby("city")
            .agg(lat=("lat", "median"), lon=("lon", "median"), n=("lat", "size"))
            .sort_values("n", ascending=False)
        )

        # مراكز كل المدن (لعمود dist_own_city_km)
        usable_cities = city_stats[city_stats["n"] >= self.min_city_coords]
        self.city_centers_ = {
            c: (float(r["lat"]), float(r["lon"]))
            for c, r in usable_cities.iterrows()
        }

        # أشهر المدن في الداتا (لأعمدة dist_hub_<city>_km)
        min_count = max(self.min_city_coords, int(len(valid) * self.min_hub_share))
        top_cities = city_stats[city_stats["n"] >= min_count].head(self.max_hubs)
        self.hub_coords_ = {
            f"dist_hub_{_slugify(c)}_km": (float(r["lat"]), float(r["lon"]))
            for c, r in top_cities.iterrows()
        }

        return self

    def _dist_km(self, lat1, lon1, lat2, lon2):
        return np.sqrt(((lat1 - lat2) * 111.32) ** 2 + ((lon1 - lon2) * self.lon_km_per_deg_) ** 2)

    def transform(self, X):
        out = X.copy()
        city = out["City"].astype("object")
        place = out["place_name"].astype("object")
        dev = out["developer_name"].astype("object")

        # 1) مفتاح مكان صريح يمنع تداخل الأسماء المتشابهة بين المدن
        out["place_key_fe"] = (
            city.fillna("Unknown").astype(str)
            + " | "
            + place.fillna("Unknown").astype(str)
        )

        # 2) معادلة التمويل
        dp = pd.to_numeric(out["down_payment_pct"], errors="coerce")
        yrs = pd.to_numeric(out["installment_years"], errors="coerce")
        out["financed_years"] = (1.0 - dp / 100.0) * yrs
        out["is_cash_flag"] = np.where(
            dp.isna() & yrs.isna(),
            np.nan,
            ((dp >= 99.5) & (yrs.fillna(0) <= 0.01)).astype(float),
        )

        # 3) نسب المساحة والغرف + مقارنة المساحة بمتوسط الكمبوند
        area = pd.to_numeric(out["Area"], errors="coerce")
        beds = pd.to_numeric(out["Bedrooms"], errors="coerce").clip(lower=1)
        baths = pd.to_numeric(out["Bathrooms"], errors="coerce").clip(lower=1)
        out["area_per_bedroom"] = area / beds
        out["bath_per_bedroom"] = baths / beds
        out["area_per_room"] = area / (beds + baths)
        place_med = out["place_key_fe"].map(self.place_area_med_).fillna(self.global_area_med_)
        out["area_vs_place_med"] = area / place_med

        # 4) إشارات مكانية ديناميكية من إحداثيات Train
        lat = pd.to_numeric(out["Latitude"], errors="coerce")
        lon = pd.to_numeric(out["Longitude"], errors="coerce")
        out["lat_plus_lon"] = lat + lon
        out["lat_minus_lon"] = lat - lon

        # بُعد الشقة عن مركز مدينتها (لكل المدن)
        own_lat = city.map(lambda c: self.city_centers_.get(c, (self.global_lat_med_, self.global_lon_med_))[0])
        own_lon = city.map(lambda c: self.city_centers_.get(c, (self.global_lat_med_, self.global_lon_med_))[1])
        out["dist_own_city_km"] = self._dist_km(lat, lon, own_lat, own_lon)

        # بُعد الشقة عن أشهر المدن في الداتا + أقرب مركز رئيسي
        hub_dists = []
        for col_name, (h_lat, h_lon) in self.hub_coords_.items():
            d = self._dist_km(lat, lon, h_lat, h_lon)
            out[col_name] = d
            hub_dists.append(d.to_numpy(dtype=float))

        if hub_dists:
            mat = np.vstack(hub_dists)
            all_nan = np.isnan(mat).all(axis=0)
            out["dist_nearest_hub_km"] = np.where(all_nan, np.nan, np.nanmin(np.where(np.isnan(mat), np.inf, mat), axis=0))
        else:
            out["dist_nearest_hub_km"] = np.nan

        # 5) عدد الإعلانات (مؤشر ثقة للـ TargetEncoder)
        out["place_freq_log"] = np.log1p(out["place_key_fe"].map(self.place_counts_).fillna(0))
        out["dev_freq_log"] = np.log1p(dev.map(self.dev_counts_).fillna(0))

        return out


class PricePerSqmRegressor(BaseEstimator, RegressorMixin):
    """يدرّب الموديل على (Price / Area) ويرجّع السعر الإجمالي بالجنيه أوتوماتيك في predict()."""
    def __init__(self, estimator):
        self.estimator = estimator

    def fit(self, X, y):
        area = pd.to_numeric(X["Area"], errors="coerce").to_numpy(dtype=float)
        self.estimator_ = clone(self.estimator)
        self.estimator_.fit(X, np.asarray(y, dtype=float) / area)
        return self

    def predict(self, X):
        area = pd.to_numeric(X["Area"], errors="coerce").to_numpy(dtype=float)
        return self.estimator_.predict(X) * area