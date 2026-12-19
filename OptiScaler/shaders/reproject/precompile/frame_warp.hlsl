// DX12 standalone first-person path. The ABI through SimStartMouse matches ReprojectionParams.
cbuffer Params : register(b0)
{
    float4 Reserved[8];
    float4 Calibration;
    float PixelAngle;
    float MaxYaw;
    float MaxPitch;
    uint LateLatch;
    int2 MouseDelta;
    int2 SimStartMouse;
};
cbuffer LiveInput : register(b1)
{
    int2 LiveMouse;
    int2 Padding;
};
RWStructuredBuffer<float4> Latched : register(u3);

[numthreads(1, 1, 1)]
void CSMain()
{
    // A single sample for all pixels. Unsigned subtraction handles a wrapped accumulator.
    int2 delta = LateLatch != 0 ? asint(asuint(LiveMouse) - asuint(SimStartMouse)) : MouseDelta;
    float2 mouse = float2(delta) * PixelAngle;
    float2 a = float2(dot(mouse, Calibration.xy), dot(mouse, Calibration.zw));
    float angle = length(a);
    float3 limits = float3(PixelAngle, MaxYaw, MaxPitch);
    // FXC can fold floating-point finiteness checks under its normal optimizations.
    // Validate raw exponent/sign bits, including the unused axis and a wrapped INT_MIN.
    uint3 bits = asuint(limits);
    if (any(bits < 0x00800000u) || any(bits >= 0x7f800000u) ||
        any((asuint(Calibration) & 0x7fffffffu) >= 0x7f800000u) ||
        (asuint(angle) & 0x7fffffffu) >= 0x7f800000u || angle < 1e-7f ||
        any(abs(float2(delta)) > 8192.0f) || any(abs(a) > limits.yz))
    {
        Latched[0] = float4(1, 0, 0, 0);
        Latched[1] = float4(0, 1, 0, 0);
        Latched[2] = float4(0, 0, 1, 0);
        Latched[3] = 0;
        return;
    }

    // Exponential map in camera space. The centre ray moves toward camera right/up.
    float2 n = float2(-a.y, a.x) / angle;
    float s, c;
    sincos(angle, s, c);
    float2 k = n * (1.0f - c);
    Latched[0] = float4(n.x * k.x + c, n.x * k.y, -n.y * s, 0);
    Latched[1] = float4(n.y * k.x, n.y * k.y + c, n.x * s, 0);
    Latched[2] = float4(n.y * s, -n.x * s, c, 0);
    Latched[3] = float4(float2(delta), 0, 0);
}
