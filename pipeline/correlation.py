import logging
import pandas as pd
from .features import select_features

logger = logging.getLogger(__name__)

def process_dataset(name, dataset_df):
    """
    Delegates robust feature selection to the specialized function in features.py.
    """
    # select_features expects numeric columns + target + Date/time_idx
    # It handles correlation, weak signals, and importance-based pruning.
    final_df = select_features(
        df=dataset_df,
        target_col='target',
        name=name,
        min_features=15
    )
    
    return final_df
