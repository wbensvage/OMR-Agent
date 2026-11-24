import pytest
from omr_agent.data.pdmx_external import split_from_shard
@pytest.mark.parametrize("name,split",[("data/train-00000-of-00039.parquet","train"),("data/test-00000-of-00001.parquet","test"),("data/val-00000-of-00001.parquet","val")])
def test_original_split_is_not_always_training(name,split):
    assert split_from_shard(name)==split
@pytest.mark.parametrize("name",["../train-00000-of-00039.parquet","/data/test-00000-of-00001.parquet","data/unknown-00000-of-00001.parquet","train.parquet"])
def test_ambiguous_or_escaping_shards_rejected(name):
    with pytest.raises(ValueError):split_from_shard(name)
