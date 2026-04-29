def time_series_split(df, train_size=0.70, val_size=0.15):

    df = df.sort_values('Date').reset_index(drop=True)

    n = len(df)

    train_end = int(n * train_size)
    val_end = int(n * (train_size + val_size))

    train_df = df.iloc[:train_end]
    val_df = df.iloc[train_end:val_end]
    test_df = df.iloc[val_end:]

    print("\nDataset Segmentation:")
    print("Train:", train_df.shape)
    print("Validation:", val_df.shape)
    print("Test:", test_df.shape)

    return train_df, val_df, test_df

def split_features_target(df, target_col='target'):

    X = df.drop(columns=[target_col, 'Date'])
    y = df[target_col]

    return X, y

# Demo Usage
# india_train, india_val, india_test = time_series_split(india_cleaned)

# X_train_india, y_train_india = split_features_target(india_train)
# X_val_india, y_val_india = split_features_target(india_val)
# X_test_india, y_test_india = split_features_target(india_test)