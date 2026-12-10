// bunseki lsltest: the start of every test script the runner generates (src/bunseki/lsltest/). It reports values
// to the owner, typed and exact, on lines the runner reads back:
//   BUNSEKI|t|<run>|<tag>|<part>/<parts>|<body>
// Tags: CTX (the region and VM), R|<case> (a result), W|<action> (the runner should act: touch...), END.
// Encodings, decoded by lsltest/values.py:
//   i:<decimal>   f:<float>   s:<base64 of the text>   k:<base64 of the key's text>
//   v:<f>,<f>,<f>   r:<f>,<f>,<f>,<f>   l:<element>;<element>...   (elements are any of the above)
// A float is exact: [-]0x<hex mantissa>p<exponent> (what Python's float.fromhex reads), or nan, inf, -inf; a
// trailing ~ means the value had more precision than a 32-bit float (it shouldn't, in LSL).

string T_PREFIX = "BUNSEKI|t|@RUN@|";

t_say(string tag, string body)
{
    integer n = llStringLength(body);
    integer parts = (n + 899) / 900;   // llOwnerSay stops at 1,024 bytes; every encoding is ASCII
    if (parts < 1) parts = 1;
    integer k;
    for (k = 0; k < parts; ++k)
    {
        llOwnerSay(T_PREFIX + tag + "|" + (string)(k + 1) + "/" + (string)parts + "|"
            + llGetSubString(body, k * 900, k * 900 + 899));
        @PACE@
    }
}

string t_hex(integer m)
{
    string h = "";
    do
    {
        h = llGetSubString("0123456789abcdef", m & 15, m & 15) + h;
        m = m >> 4;
    }
    while (m);
    return h;
}

// The float as mantissa * 2^exponent: halving and doubling are exact, so scaling into [2^23, 2^24) leaves a whole
// number, whatever the float was (subnormals included).
string t_fx(float f)
{
    if (f != f) return "nan";
    string sign = "";
    if (f == 0.0)
    {
        if (llGetSubString((string)f, 0, 0) == "-") sign = "-";
        return sign + "0x0p0";
    }
    if (f < 0.0)
    {
        sign = "-";
        f = -f;
    }
    if (f * 0.5 == f) return sign + "inf";
    integer e = 0;
    while (f >= 16777216.0)
    {
        f = f * 0.5;
        ++e;
    }
    while (f < 8388608.0)
    {
        f = f * 2.0;
        --e;
    }
    integer m = (integer)f;
    string out = sign + "0x" + t_hex(m) + "p" + (string)e;
    if ((float)m != f) out += "~";
    return out;
}

string t_i(integer v) { return "i:" + (string)v; }
string t_f(float v) { return "f:" + t_fx(v); }
string t_s(string v) { return "s:" + llStringToBase64(v); }
string t_k(key v) { return "k:" + llStringToBase64((string)v); }
string t_v(vector v) { return "v:" + t_fx(v.x) + "," + t_fx(v.y) + "," + t_fx(v.z); }
string t_r(rotation v) { return "r:" + t_fx(v.x) + "," + t_fx(v.y) + "," + t_fx(v.z) + "," + t_fx(v.s); }

string t_l(list l)
{
    integer n = llGetListLength(l);
    list out = [];
    integer i;
    for (i = 0; i < n; ++i)
    {
        integer t = llGetListEntryType(l, i);
        if (t == TYPE_INTEGER) out += t_i(llList2Integer(l, i));
        else if (t == TYPE_FLOAT) out += t_f(llList2Float(l, i));
        else if (t == TYPE_STRING) out += t_s(llList2String(l, i));
        else if (t == TYPE_KEY) out += t_k(llList2Key(l, i));
        else if (t == TYPE_VECTOR) out += t_v(llList2Vector(l, i));
        else if (t == TYPE_ROTATION) out += t_r(llList2Rot(l, i));
        else out += "?:" + (string)t;
    }
    return "l:" + llDumpList2String(out, ";");
}

// Where and on what this ran: simulator version and channel, region, time, the script's memory limit (tells the VM).
t_ctx()
{
    t_say("CTX", llDumpList2String([
        llStringToBase64(llGetEnv("simulator_version")),
        llStringToBase64(llGetEnv("sim_channel")),
        llStringToBase64(llGetRegionName()),
        llStringToBase64(llGetTimestamp()),
        llGetMemoryLimit()], ";"));
}

// A result, by the case's name; the value already encoded by t_i, t_f... (script cases call this themselves).
t_result(string name, string encoded) { t_say("R|" + name, encoded); }

// Ask the runner to act (touch, sit, wait) and carry on when the event the action causes comes.
t_wait(string action) { t_say("W|" + action, ""); }

// The last line: the runner stops listening, and the script removes itself.
t_end()
{
    t_say("END", "");
    llRemoveInventory(llGetScriptName());
}
