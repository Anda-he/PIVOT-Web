"""Small LIBERO / LIBERO-PRO adapter for simulator-backed action selection."""
import copy
import numpy as np


MAX_CONTROLS = {'libero_spatial': 220, 'libero_object': 280,
                'libero_goal': 300, 'libero_10': 520}


def control_limit(suite):
    return MAX_CONTROLS[suite.removesuffix('_swap')]


def packet(obs, instruction):
    from openpi_client import image_tools

    def camera(image):
        image = np.ascontiguousarray(image[::-1, ::-1])
        return image_tools.convert_to_uint8(image_tools.resize_with_pad(image, 224, 224))

    q = obs['robot0_eef_quat'].copy()
    q[3] = np.clip(q[3], -1, 1)
    den = np.sqrt(1 - q[3] ** 2)
    rotation = np.zeros(3) if np.isclose(den, 0) else q[:3] * 2 * np.arccos(q[3]) / den
    return {'observation/image': camera(obs['agentview_image']),
            'observation/wrist_image': camera(obs['robot0_eye_in_hand_image']),
            'observation/state': np.concatenate([obs['robot0_eef_pos'], rotation,
                                                obs['robot0_gripper_qpos']]),
            'prompt': instruction}


class LiberoSimulator:
    """Wrap the official OffScreenRenderEnv. Requires compatible robosuite/MuJoCo.

    Snapshot more than qpos/qvel: controller and observable state matter when
    trying several action chunks from the same physical state.
    """
    def __init__(self, suite, task_id, initialization, render_device=0):
        from libero.libero import benchmark
        from libero.libero.envs import OffScreenRenderEnv
        suite = benchmark.get_benchmark_dict()[suite](); task = suite.get_task(task_id)
        self.task_name = task.name
        self.instruction = task.language
        self.env = OffScreenRenderEnv(bddl_file_name=suite.get_task_bddl_file_path(task_id),
                                      camera_heights=256, camera_widths=256,
                                      render_gpu_device_id=render_device)
        np.random.seed(7)
        self.env.seed(7)
        self.env.reset()
        self.obs = self.env.set_init_state(suite.get_task_init_states(task_id)[initialization])
        for _ in range(10):
            self.step(np.array([0.] * 6 + [-1.]))

    def observe(self):
        return packet(self.obs, self.instruction)

    def step(self, action):
        self.obs, _, _, _ = self.env.step(np.asarray(action).tolist())
        return bool(self.env.check_success())

    def snapshot(self):
        e = self.env.env
        return dict(data=copy.copy(self.env.sim.data._data),
                    env={k: copy.deepcopy(getattr(e, k)) for k in ('timestep', 'cur_time', 'done', '_obs_cache')},
                    observables={k: copy.deepcopy(v.__dict__) for k, v in e._observables.items()},
                    controllers=[copy.deepcopy({k: v for k, v in r.controller.__dict__.items() if k != 'sim'}) for r in e.robots],
                    robot=[(r.gripper.current_action.copy(), {k: copy.deepcopy(v) for k, v in r.__dict__.items() if k.startswith('recent_')}, copy.deepcopy(getattr(r, 'torques', None))) for r in e.robots],
                    objects=[(o, copy.deepcopy(o.object_properties)) for o in list(e.objects_dict.values()) + list(e.fixtures_dict.values())],
                    model={k: getattr(self.env.sim.model, k).copy() for k in ('body_pos', 'body_quat', 'geom_rgba', 'site_rgba', 'mat_rgba', 'light_active') if hasattr(self.env.sim.model, k)},
                    rng=np.random.get_state())

    def restore(self, snapshot):
        e = self.env.env
        self.env.sim.data._data = copy.copy(snapshot['data'])
        for k, value in snapshot['model'].items():
            getattr(self.env.sim.model, k)[:] = value
        for obj, value in snapshot['objects']:
            obj.object_properties = copy.deepcopy(value)
        for k, value in snapshot['env'].items():
            setattr(e, k, copy.deepcopy(value))
        for k, value in snapshot['observables'].items():
            e._observables[k].__dict__.clear()
            e._observables[k].__dict__.update(copy.deepcopy(value))
        for robot, controller, (gripper, buffers, torques) in zip(e.robots, snapshot['controllers'], snapshot['robot']):
            sim = robot.controller.sim
            robot.controller.__dict__.clear()
            robot.controller.__dict__.update(copy.deepcopy(controller))
            robot.controller.sim = sim
            robot.gripper.current_action = gripper.copy()
            for k, value in buffers.items():
                setattr(robot, k, copy.deepcopy(value))
            if torques is not None:
                robot.torques = copy.deepcopy(torques)
        np.random.set_state(snapshot['rng'])
        self.obs = e._get_observations()

    def close(self):
        self.env.close()


def load_actor(checkpoint, config_name='pi05_libero', device='cuda', adapter=None):
    """Use the upstream OpenPI policy, with explicit noise and ten flow steps."""
    import dataclasses
    from openpi.policies import policy_config
    from openpi.training import config, checkpoints
    from pathlib import Path
    cfg = config.get_config(config_name)
    cfg = dataclasses.replace(cfg, model=dataclasses.replace(cfg.model, pytorch_compile_mode=None))
    data = cfg.data.create(cfg.assets_dirs, cfg.model)
    checkpoint = Path(checkpoint)
    stats_dir = checkpoint / 'assets' if (checkpoint / 'assets' / data.asset_id).exists() else checkpoint
    stats = checkpoints.load_norm_stats(stats_dir, data.asset_id)
    policy = policy_config.create_trained_policy(cfg, checkpoint, sample_kwargs={'num_steps': 10},
                                                 pytorch_device=device, norm_stats=stats)
    if adapter is not None:
        import torch
        from .openpi_training import add_lora
        add_lora(policy._model)
        state = torch.load(adapter, map_location='cpu', weights_only=True)
        expected = {k for k in policy._model.state_dict() if 'lora_A' in k or 'lora_B' in k}
        if set(state) != expected:
            raise ValueError('adapter keys do not match the model')
        policy._model.load_state_dict(state, strict=False)
        policy._model.eval()

    def actor(obs, noise, flow_steps):
        if flow_steps != 10:
            raise ValueError('This policy uses ten flow steps')
        return np.asarray(policy.infer(obs, noise=noise)['actions'])[:, :7]

    if policy._is_pytorch_model:
        # The LIBERO actor was evaluated with four proposals per native batch.
        import torch
        import jax
        from openpi.models import model as model_api

        @torch.inference_mode()
        def sample_batch(obs, noise, flow_steps):
            if flow_steps != 10:
                raise ValueError('This policy uses ten flow steps')
            noise = np.asarray(noise, dtype=np.float32)
            outputs = []
            for start in range(0, len(noise), 4):
                work = noise[start:start+4]
                inputs = [policy._input_transform(dict(obs)) for _ in work]
                batch = jax.tree.map(lambda *x: torch.from_numpy(np.stack(x)).to(device), *inputs)
                actions = policy._model.sample_actions(device, model_api.Observation.from_dict(batch),
                                                       noise=torch.as_tensor(work, device=device), num_steps=10)
                for i in range(len(work)):
                    result = policy._output_transform({'state': batch['state'][i].cpu().numpy(),
                                                        'actions': actions[i].float().cpu().numpy()})
                    outputs.append(np.asarray(result['actions'])[:, :7])
            return np.stack(outputs)

        actor.sample_batch = sample_batch
        actor.microbatch = 4

    return actor
