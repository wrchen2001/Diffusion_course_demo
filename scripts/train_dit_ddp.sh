CUDA_VISIBLE_DEVICES=2,3 torchrun --nproc-per-node=4 --master-port=12345 ./train_dit_ddp.py



nohup env CUDA_VISIBLE_DEVICES=2,3 PYTHONUNBUFFERED=1 \
  torchrun --nproc-per-node=2 --master-port=12345 ./train_dit_ddp.py \
  > logs/train_dit.log 2>&1 < /dev/null &
