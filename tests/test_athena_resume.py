import unittest
from unittest.mock import Mock
from tools.athena_resume import plan, device
from tools.athena_gpu_gate import check

POD = dict(id="example4", status="EXITED", dataCenterId="EU-SE-1", cloud="SECURE",
           gpu=dict(id="NVIDIA A40", count=0),
           mounts=dict(persistent=dict(path="/workspace", size=100)),
           restarts=dict(policy="NEVER", terminateOnExit=False))


class ResumeTests(unittest.TestCase):
    def test_plan_only(self):
        result = plan(dict(POD, env={"secret": "private"}), POD["id"])
        self.assertFalse(result["launch_authorized"])
        self.assertNotIn("private", str(result))
        self.assertIn("gpuCount: 1", result["graphql"]["query"])
        self.assertEqual(check(POD, "before", None), "require_one_gpu")

    def test_refuse_wrong_target(self):
        for changes in (dict(id="other"), dict(status="RUNNING"), dict(mounts={}),
                        dict(restarts={}), dict(dataCenterId="other"), dict(cloud="COMMUNITY"),
                        dict(gpu={"id":"NVIDIA A40","count":False}),
                        dict(gpu={"id":"other","count":0})):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                plan(dict(POD, **changes), POD["id"])

    def test_cuda(self):
        cuda = Mock()
        cuda.is_available.return_value = True
        cuda.device_count.return_value = 1
        cuda.get_device_name.return_value = "NVIDIA A40"
        cuda.is_bf16_supported.return_value = True
        cuda.mem_get_info.return_value = (20 << 30, 48 << 30)
        self.assertTrue(device(cuda)["native_bf16"])
        cuda.is_bf16_supported.assert_called_with(including_emulation=False)
        for attr, value in (("is_available", False), ("device_count", 0), ("device_count", 2),
                            ("get_device_name", "other"), ("is_bf16_supported", False),
                            ("mem_get_info", (19 << 30, 48 << 30))):
            with self.subTest(attr=attr), self.assertRaises(ValueError):
                fake = Mock(wraps=cuda)
                getattr(fake, attr).return_value = value
                device(fake)
