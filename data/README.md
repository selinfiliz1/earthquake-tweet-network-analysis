# Data

No tweets are stored in this repository. Place the raw file here as `turkey_earthquake_tweets.csv`.

Expected columns: `id, user_name, user_location, user_description, user_created, user_followers, user_friends, user_favourites, user_verified, date, text, hashtags, source, retweets, favorites, is_retweet`

`src/build_dataset.py` writes `tweet_kategorileri_dengeli.csv` to this folder. Both files are git-ignored.
