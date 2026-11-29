# Primary-source excerpts for hardware audit

Fetched 2026-11-29 from mamedev/mame. Repository commit used for pin verification: `dc524e15acfddf13d94455a0c59e7a8ae36ee228` (2026-11-28T19:47:02Z). `stv.cpp`, `315-5881_crypt.cpp`, and `saturn_scu.cpp` were also fetched by this exact ref and matched the default-branch blob SHA. `sat_console.cpp` was fetched directly by this ref. The other small supporting files were fetched from the default branch in the same session; their blob SHA is recorded below.

These are source excerpts, not game ROM data. Each source's license/copyright header is retained.

## stv.cpp

Source: https://github.com/mamedev/mame/blob/master/src/mame/sega/stv.cpp

Blob SHA: `f0995a90e64139c93c03cde1e135cccd91730463`

// license:LGPL-2.1+
// copyright-holders:David Haywood, Angelo Salese, Olivier Galibert, Mariusz Wojcieszek, R. Belmont
// thanks-to: Guru, Fabien, Runik, Charles MacDonald

### Lines 327-410

```cpp
327: // ST-V hookup for 315-5881 encryption/compression chip
328: 
329: /*
330:  Known ST-V Games using this kind of protection
331: 
332:  Astra Superstars (text layer gfx transfer)
333:  Elandoree (gfx transfer of textures)
334:  Final Fight Revenge (boot vectors etc.)
335:  Radiant Silvergun (game start protection)
336:  Steep Slope Sliders (gfx transfer of character portraits)
337:  Tecmo World Cup '98 (Tecmo logo, player movement)
338: 
339: */
340: 
341: /*************************************
342: *
343: * Common Handlers
344: *
345: *************************************/
346: 
347: // TODO: handle this as A-Bus slot option
348: uint32_t stv_state::common_prot_r(offs_t offset)
349: {
350: 	uint32_t *ROM = (uint32_t *)memregion("abus")->base();
351: 
352: 	if(m_abus_protenable & 0x00010000)//protection calculation is activated
353: 	{
354: 		if(offset == 3)
355: 		{
356: 			uint8_t* base;
357: 			uint16_t res = m_cryptdevice->do_decrypt(base);
358: 			uint16_t res2 = m_cryptdevice->do_decrypt(base);
359: 			res = ((res & 0xff00) >> 8) | ((res & 0x00ff) << 8);
360: 			res2 = ((res2 & 0xff00) >> 8) | ((res2 & 0x00ff) << 8);
361: 
362: 			return res2 | (res << 16);
363: 		}
364: 		return m_a_bus[offset];
365: 	}
366: 	else
367: 	{
368: 		if(m_a_bus[offset] != 0) return m_a_bus[offset];
369: 		else return ROM[(0x02fffff0/4)+offset];
370: 	}
371: }
372: 
373: 
374: uint16_t stv_state::crypt_read_callback(uint32_t addr)
375: {
376: 	uint16_t dat= m_maincpu->space().read_word((0x02000000+2*addr));
377: 	return ((dat&0xff00)>>8)|((dat&0x00ff)<<8);
378: }
379: 
380: void stv_state::common_prot_w(offs_t offset, uint32_t data, uint32_t mem_mask)
381: {
382: 	COMBINE_DATA(&m_a_bus[offset]);
383: 
384: 	if (offset == 0)
385: 	{
386: 		COMBINE_DATA(&m_abus_protenable);
387: 	}
388: 	else if(offset == 2)
389: 	{
390: 		if (ACCESSING_BITS_16_31) m_cryptdevice->set_addr_low(data >> 16);
391: 		if (ACCESSING_BITS_0_15) m_cryptdevice->set_addr_high(data&0xffff);
392: 
393: 	}
394: 	else if(offset == 3)
395: 	{
396: 		COMBINE_DATA(&m_abus_protkey);
397: 
398: 		m_cryptdevice->set_subkey(m_abus_protkey>>16);
399: 	}
400: }
401: 
402: void stv_state::install_common_protection()
403: {
404: 	m_maincpu->space(AS_PROGRAM).install_read_handler(0x4fffff0, 0x4ffffff, read32sm_delegate(*this, FUNC(stv_state::common_prot_r)));
405: 	m_maincpu->space(AS_PROGRAM).install_write_handler(0x4fffff0, 0x4ffffff, write32s_delegate(*this, FUNC(stv_state::common_prot_w)));
406: }
407: 
408: void stv_state::stv_register_protection_savestates()
409: {
410: 	save_item(NAME(m_a_bus));
```

### Lines 902-911

```cpp
902: void stv_state::init_twcup98()
903: {
904: 	m_maincpu->sh2drc_add_pcflush(0x605edde);
905: 	m_slave->sh2drc_add_pcflush(0x6062bca);
906: 
907: 	init_stv();
908: 	install_common_protection();
909: 
910: //  m_minit_boost_timeslice = m_sinit_boost_timeslice = attotime::from_usec(5);
911: }
```

### Lines 1063-1092

```cpp
1063: void stv_state::stv_mem(address_map &map)
1064: {
1065: 	map(0x00000000, 0x0007ffff).rom().mirror(0x20000000).region("bios", 0); // bios
1066: 	map(0x00100000, 0x0010007f).mirror(0x2007ff80).m(m_smpc_hle, FUNC(smpc_hle_device::io_map));
1067: 	map(0x00180000, 0x0018ffff).rw(FUNC(stv_state::backupram_r), FUNC(stv_state::backupram_w)).share("share1");
1068: 	map(0x00200000, 0x002fffff).ram().mirror(0x20100000).share("workram_l");
1069: //  map(0x00400000, 0x0040003f).rw(FUNC(stv_state::ioga_r), FUNC(stv_state::ioga_w)).umask32(0x00ff00ff);
1070: 	map(0x00400000, 0x0040001f).mirror(0x20).rw("ioga", FUNC(sega_315_5649_device::read), FUNC(sega_315_5649_device::write)).umask32(0x00ff00ff);
1071: 	map(0x01000000, 0x017fffff).w("dcc", FUNC(saturn_dcc_device::minit_w));
1072: 	map(0x01800000, 0x01ffffff).w("dcc", FUNC(saturn_dcc_device::sinit_w));
1073: 	map(0x02000000, 0x04ffffff).rom().mirror(0x20000000).region("abus", 0); // cartridge
1074: 	/* Sound */
1075: 	map(0x05a00000, 0x05afffff).rw(FUNC(stv_state::soundram_r), FUNC(stv_state::soundram_w));
1076: 	map(0x05b00000, 0x05b00fff).rw("scsp", FUNC(scsp_device::read), FUNC(scsp_device::write));
1077: 	/* VDP1 */
1078: 	map(0x05c00000, 0x05c7ffff).rw(FUNC(stv_state::vdp1_vram_r), FUNC(stv_state::vdp1_vram_w));
1079: 	map(0x05c80000, 0x05cbffff).rw(FUNC(stv_state::vdp1_framebuffer0_r), FUNC(stv_state::vdp1_framebuffer0_w));
1080: 	map(0x05d00000, 0x05d0001f).rw(FUNC(stv_state::vdp1_regs_r), FUNC(stv_state::vdp1_regs_w));
1081: 	/* VDP2 */
1082: 	map(0x05e00000, 0x05e7ffff).mirror(0x80000).rw(FUNC(stv_state::vdp2_vram_r), FUNC(stv_state::vdp2_vram_w));
1083: 	map(0x05f00000, 0x05f7ffff).rw(FUNC(stv_state::vdp2_cram_r), FUNC(stv_state::vdp2_cram_w));
1084: 	map(0x05f80000, 0x05fbffff).rw(FUNC(stv_state::vdp2_regs_r), FUNC(stv_state::vdp2_regs_w));
1085: 	map(0x05f80000, 0x05fbffff).m(m_vdp2, FUNC(saturn_vdp2_device::regs_map));
1086: 	/* SCU */
1087: 	map(0x05fe0000, 0x05fe00cf).m(m_scu, FUNC(saturn_scu_device::regs_map));
1088: 
1089: 	map(0x06000000, 0x060fffff).ram().mirror(0x21f00000).share("workram_h");
1090: 	map(0x60000000, 0x600003ff).nopw();
1091: 	map(0xc0000000, 0xc00007ff).ram(); // cache RAM
1092: }
```

### Lines 1118-1128

```cpp
1118: // same as base saturn
1119: void stv_state::sound_mem(address_map &map)
1120: {
1121: 	map(0x000000, 0x0fffff).before_delay(NAME([](offs_t) { return 1; })).ram().share("sound_ram");
1122: 	map(0x100000, 0x100fff).before_delay(NAME([](offs_t) { return 1; })).rw("scsp", FUNC(scsp_device::read), FUNC(scsp_device::write));
1123: }
1124: 
1125: void stv_state::scsp_mem(address_map &map)
1126: {
1127: 	map(0x000000, 0x0fffff).ram().share("sound_ram");
1128: }
```

### Lines 1138-1180

```cpp
1138: void stv_state::stv_select_game(int gameno)
1139: {
1140: 	if (m_prev_gamebank_select != gameno)
1141: 	{
1142: 		if (m_cart_reg[gameno] && m_cart_reg[gameno]->base())
1143: 			memcpy(memregion("abus")->base(), m_cart_reg[gameno]->base(), 0x3000000);
1144: 		else
1145: 			memset(memregion("abus")->base(), 0x00, 0x3000000); // TODO: 1-filled?
1146: 
1147: 		m_prev_gamebank_select = gameno;
1148: 	}
1149: }
1150: 
1151: uint8_t stv_state::pdr1_input_r()
1152: {
1153: 	return (m_pdr[0]->read() & 0x40) | 0x3f;
1154: }
1155: 
1156: 
1157: uint8_t stv_state::pdr2_input_r()
1158: {
1159: 	return (m_pdr[1]->read() & ~0x19) | 0x18 | (m_eeprom->do_read() << 0);
1160: }
1161: 
1162: 
1163: void stv_state::pdr1_output_w(uint8_t data)
1164: {
1165: 	m_eeprom->clk_write((data & 0x08) ? ASSERT_LINE : CLEAR_LINE);
1166: 	m_eeprom->di_write((data >> 4) & 1);
1167: 	m_eeprom->cs_write((data & 0x04) ? ASSERT_LINE : CLEAR_LINE);
1168: 
1169: 	stv_select_game(data & 3);
1170: }
1171: 
1172: void stv_state::pdr2_output_w(uint8_t data)
1173: {
1174: 	m_audiocpu->set_input_line(INPUT_LINE_RESET, (data & 0x10) ? ASSERT_LINE : CLEAR_LINE);
1175: 	m_en_68k = ((data & 0x10) >> 4) ^ 1;
1176: 
1177: 	// TODO: SCSP reset line (at bit 3?)
1178: 	if(data & 8)
1179: 		logerror("PDR2: data 0x8 active!\n");
1180: }
```

### Lines 1183-1245

```cpp
1183: void stv_state::stv(machine_config &config)
1184: {
1185: 	/* basic machine hardware */
1186: 	SH7604(config, m_maincpu, MASTER_CLOCK_352/2); // 28.6364 MHz
1187: 	m_maincpu->set_addrmap(AS_PROGRAM, &stv_state::stv_mem);
1188: 	m_maincpu->set_is_slave(0);
1189: 	m_maincpu->set_irq_acknowledge_callback(m_scu, FUNC(saturn_scu_device::irq_ack_cb));
1190: 	TIMER(config, "scantimer").configure_scanline(FUNC(stv_state::saturn_scanline), "screen", 0, 1);
1191: 
1192: 	SH7604(config, m_slave, MASTER_CLOCK_352/2); // 28.6364 MHz
1193: 	m_slave->set_addrmap(AS_PROGRAM, &stv_state::stv_mem);
1194: 	m_slave->set_is_slave(1);
1195: 	m_slave->set_irq_acknowledge_callback(m_dcc, FUNC(saturn_dcc_device::irq_ack_cb));
1196: 
1197: 	SATURN_DCC(config, m_dcc, MASTER_CLOCK_352);
1198: 	m_dcc->set_master_cpu(m_maincpu);
1199: 	m_dcc->set_slave_cpu(m_slave);
1200: 
1201: 	M68000(config, m_audiocpu, 11289600); //11.2896 MHz
1202: 	m_audiocpu->set_addrmap(AS_PROGRAM, &stv_state::sound_mem);
1203: 	m_audiocpu->reset_cb().set(FUNC(stv_state::m68k_reset_callback));
1204: 
1205: 	SATURN_SCU(config, m_scu, MASTER_CLOCK_352);
1206: 	m_scu->set_hostcpu(m_maincpu);
1207: 	m_scu->main_dtack_cb().set_inputline(m_maincpu, INPUT_LINE_HALT);
1208: 	m_scu->main_dtack_cb().append_inputline(m_slave, INPUT_LINE_HALT);
1209: 	m_scu->sound_dtack_cb().set_inputline(m_audiocpu, INPUT_LINE_HALT);
1210: 	m_scu->main_steal_cb().set([this] (u8 data) {
1211: 		m_maincpu->adjust_icount(-data);
1212: 		m_slave->adjust_icount(-data);
1213: 	});
1214: 	m_scu->sound_steal_cb().set([this] (u8 data) {
1215: 		m_audiocpu->adjust_icount(-data);
1216: 	});
1217: 
1218: 	SMPC_HLE(config, m_smpc_hle, XTAL(4'000'000));
1219: 	m_smpc_hle->set_screen_tag("screen");
1220: 	m_smpc_hle->set_region_code(1); // 1 - Japan, configured via jumpers, should be added to input ports as DIPSW ?
1221: 	m_smpc_hle->pdr1_in_handler().set(FUNC(stv_state::pdr1_input_r));
1222: 	m_smpc_hle->pdr2_in_handler().set(FUNC(stv_state::pdr2_input_r));
1223: 	m_smpc_hle->pdr1_out_handler().set(FUNC(stv_state::pdr1_output_w));
1224: 	m_smpc_hle->pdr2_out_handler().set(FUNC(stv_state::pdr2_output_w));
1225: 	m_smpc_hle->master_reset_handler().set(FUNC(stv_state::master_sh2_reset_w));
1226: 	m_smpc_hle->master_nmi_handler().set(FUNC(stv_state::master_sh2_nmi_w));
1227: 	m_smpc_hle->slave_reset_handler().set(FUNC(stv_state::slave_sh2_reset_w));
1228: //  m_smpc_hle->sound_reset_handler().set(FUNC(stv_state::sound_68k_reset_w)); // ST-V games controls reset line via PDR2
1229: 	m_smpc_hle->system_reset_handler().set(FUNC(stv_state::system_reset_w));
1230: 	m_smpc_hle->system_halt_handler().set(FUNC(stv_state::system_halt_w));
1231: 	m_smpc_hle->dot_select_handler().set(FUNC(stv_state::dot_select_w));
1232: 	m_smpc_hle->interrupt_handler().set(m_scu, FUNC(saturn_scu_device::smpc_irq_w));
1233: 
1234: 	EEPROM_93C46_16BIT(config, "eeprom"); /* Actually AK93C45F */
1235: 
1236: 	SEGA_315_5649(config, m_ioga);
1237: 	m_ioga->in_pa_callback().set_ioport("PORTA");
1238: 	m_ioga->in_pb_callback().set_ioport("PORTB");
1239: 	m_ioga->in_pc_callback().set_ioport("PORTC");
1240: 	m_ioga->out_pd_callback().set(FUNC(stv_state::pd_output_w));
1241: 	m_ioga->in_pe_callback().set_ioport("PORTE");
1242: 	m_ioga->out_pe_callback().set([this] (uint8_t data) {
1243: 		m_billboard->write(data);
1244: 	});
1245: 	m_ioga->in_pf_callback().set_ioport("PORTF");
```

### Lines 1273-1292

```cpp
1273: 	SPEAKER(config, "speaker", 2).front();
1274: 
1275: 	SCSP(config, m_scsp, 22579200); // TODO : Unknown clock, divider
1276: 	m_scsp->set_addrmap(0, &stv_state::scsp_mem);
1277: 	m_scsp->irq_cb().set(FUNC(stv_state::scsp_irq));
1278: 	m_scsp->main_irq_cb().set(m_scu, FUNC(saturn_scu_device::sound_req_w));
1279: 	m_scsp->add_route(0, "speaker", 1.0, 0);
1280: 	m_scsp->add_route(1, "speaker", 1.0, 1);
1281: 
1282: 	SEGA_BILLBOARD(config, m_billboard);
1283: 
1284: 	config.set_default_layout(layout_segabill);
1285: }
1286: 
1287: void stv_state::stv_5881(machine_config &config)
1288: {
1289: 	stv(config);
1290: 	SEGA315_5881_CRYPT(config, m_cryptdevice);
1291: 	m_cryptdevice->set_read_cb(FUNC(stv_state::crypt_read_callback));
1292: }
```

### Lines 1498-1506

```cpp
1498: #define STV_PLAYER_INPUTS(_n_, _b1_, _b2_, _b3_,_b4_)                       \
1499: 	PORT_BIT( 0x01, IP_ACTIVE_LOW, IPT_##_b1_ ) PORT_PLAYER(_n_)            \
1500: 	PORT_BIT( 0x02, IP_ACTIVE_LOW, IPT_##_b2_ ) PORT_PLAYER(_n_)            \
1501: 	PORT_BIT( 0x04, IP_ACTIVE_LOW, IPT_##_b3_ ) PORT_PLAYER(_n_)            \
1502: 	PORT_BIT( 0x08, IP_ACTIVE_LOW, IPT_##_b4_ ) PORT_PLAYER(_n_)            \
1503: 	PORT_BIT( 0x10, IP_ACTIVE_LOW, IPT_JOYSTICK_DOWN ) PORT_PLAYER(_n_)     \
1504: 	PORT_BIT( 0x20, IP_ACTIVE_LOW, IPT_JOYSTICK_UP ) PORT_PLAYER(_n_)       \
1505: 	PORT_BIT( 0x40, IP_ACTIVE_LOW, IPT_JOYSTICK_RIGHT ) PORT_PLAYER(_n_)    \
1506: 	PORT_BIT( 0x80, IP_ACTIVE_LOW, IPT_JOYSTICK_LEFT ) PORT_PLAYER(_n_)
```

### Lines 1531-1545

```cpp
1531: 	PORT_START("PORTA")
1532: 	STV_PLAYER_INPUTS(1, BUTTON1, BUTTON2, BUTTON3, BUTTON4)
1533: 
1534: 	PORT_START("PORTB")
1535: 	STV_PLAYER_INPUTS(2, BUTTON1, BUTTON2, BUTTON3, BUTTON4)
1536: 
1537: 	PORT_START("PORTC")
1538: 	PORT_BIT( 0x01, IP_ACTIVE_LOW, IPT_COIN1 )
1539: 	PORT_BIT( 0x02, IP_ACTIVE_LOW, IPT_COIN2 )
1540: 	PORT_SERVICE_NO_TOGGLE( 0x04, IP_ACTIVE_LOW )
1541: 	PORT_BIT( 0x08, IP_ACTIVE_LOW, IPT_SERVICE1 )
1542: 	PORT_BIT( 0x10, IP_ACTIVE_LOW, IPT_START1 )
1543: 	PORT_BIT( 0x20, IP_ACTIVE_LOW, IPT_START2 )
1544: 	PORT_BIT( 0x40, IP_ACTIVE_LOW, IPT_SERVICE ) PORT_NAME("1P Push Switch (Multi Cart Select)") PORT_CODE(KEYCODE_7) // selects game in multi-cart mode
1545: 	PORT_BIT( 0x80, IP_ACTIVE_LOW, IPT_SERVICE ) PORT_NAME("2P Push Switch (Pause)") PORT_CODE(KEYCODE_8) // for games that supports it, most of them needs to be enabled in game assignment first
```

### Lines 2845-2875

```cpp
2845: ROM_START( twcup98 )
2846: 	STV_BIOS
2847: 
2848: 	ROM_REGION32_BE( 0x3000000, "cart", ROMREGION_ERASEFF )
2849: 	ROM_LOAD16_BYTE( "epr20819.24",    0x0000001, 0x0100000, CRC(d930dfc8) SHA1(f66cc955181720661a0334fe67fa5750ddf9758b) ) // tested as IC13
2850: 	ROM_RELOAD_PLAIN( 0x0200000, 0x0100000 )
2851: 	ROM_RELOAD_PLAIN( 0x0300000, 0x0100000 )
2852: 	ROM_LOAD16_WORD_SWAP( "mpr20821.12",    0x0400000, 0x0400000, CRC(2d930d23) SHA1(5fcaf4257f3639cb3aa407d2936f616499a09d97) ) // tested as IC2
2853: 	ROM_LOAD16_WORD_SWAP( "mpr20822.13",    0x0800000, 0x0400000, CRC(8b33a5e2) SHA1(d5689ac8aad63509febe9aa4077351be09b2d8d4) ) // tested as IC3
2854: 	ROM_LOAD16_WORD_SWAP( "mpr20823.14",    0x0c00000, 0x0400000, CRC(6e6d4e95) SHA1(c387d03ba27580c62ac0bf780915fdf41552df6f) ) // tested as IC4
2855: 	ROM_LOAD16_WORD_SWAP( "mpr20824.15",    0x1000000, 0x0400000, CRC(4cf18a25) SHA1(310961a5f114fea8938a3f514dffd5231e910a5a) ) // tested as IC5
2856: 
2857: 	// 610-0374-89   1998     317-5039-COM   ST-V
2858: 	ROM_PARAMETER( ":315_5881:key", "05200913" )
2859: ROM_END
2860: 
2861: ROM_START( twsoc98 )
2862: 	STV_BIOS
2863: 
2864: 	ROM_REGION32_BE( 0x3000000, "cart", ROMREGION_ERASEFF )
2865: 	ROM_LOAD16_BYTE( "epr-20820.ic24",    0x0000001, 0x0100000, CRC(b10451f9) SHA1(180b5071eaa5d6e9903da3fe4845ee2b6a93ef22) ) // tested as IC13
2866: 	ROM_RELOAD_PLAIN( 0x0200000, 0x0100000 )
2867: 	ROM_RELOAD_PLAIN( 0x0300000, 0x0100000 )
2868: 	ROM_LOAD16_WORD_SWAP( "mpr20821.12",    0x0400000, 0x0400000, CRC(2d930d23) SHA1(5fcaf4257f3639cb3aa407d2936f616499a09d97) ) // tested as IC2
2869: 	ROM_LOAD16_WORD_SWAP( "mpr20822.13",    0x0800000, 0x0400000, CRC(8b33a5e2) SHA1(d5689ac8aad63509febe9aa4077351be09b2d8d4) ) // tested as IC3
2870: 	ROM_LOAD16_WORD_SWAP( "mpr20823.14",    0x0c00000, 0x0400000, CRC(6e6d4e95) SHA1(c387d03ba27580c62ac0bf780915fdf41552df6f) ) // tested as IC4
2871: 	ROM_LOAD16_WORD_SWAP( "mpr20824.15",    0x1000000, 0x0400000, CRC(4cf18a25) SHA1(310961a5f114fea8938a3f514dffd5231e910a5a) ) // tested as IC5
2872: 
2873: 	// 610-0374-91   1998     317-5039-COM   ST-V
2874: 	ROM_PARAMETER( ":315_5881:key", "05200913" )
2875: ROM_END
```

### Lines 4474-4475

```cpp
4474: GAME( 1998, twcup98,   stvbios, stv_5881, stv,      stv_state,   init_twcup98,    ROT0,   "Tecmo",                        "Tecmo World Cup '98 (JUET 980410 V1.000)", MACHINE_NOT_WORKING | MACHINE_IMPERFECT_SOUND | MACHINE_IMPERFECT_GRAPHICS ) // some situations with the GK result in the game stalling, maybe CPU core bug??
4475: GAME( 1998, twsoc98,   twcup98, stv_5881, stv,      stv_state,   init_twcup98,    ROT0,   "Tecmo",                        "Tecmo World Soccer '98 (JUET 980410 V1.000)", MACHINE_NOT_WORKING | MACHINE_IMPERFECT_SOUND | MACHINE_IMPERFECT_GRAPHICS ) // ^^ (check)
```

## stv.h

Source: https://github.com/mamedev/mame/blob/master/src/mame/sega/stv.h

Blob SHA: `184fd68c6b801a4c96ddc4b5bd0488d523b3b52a`

// license:LGPL-2.1+
// copyright-holders:David Haywood, Angelo Salese, Olivier Galibert, Mariusz Wojcieszek, R. Belmont
#ifndef MAME_SEGA_STV_H

### Lines 15-29

```cpp
15: #include "machine/eepromser.h"
16: #include "machine/ticket.h"
17: 
18: class stv_state : public saturn_state
19: {
20: public:
21: 	stv_state(const machine_config &mconfig, device_type type, const char *tag) :
22: 		saturn_state(mconfig, type, tag),
23: 		m_cart1(*this, "stv_slot1"),
24: 		m_cart2(*this, "stv_slot2"),
25: 		m_cart3(*this, "stv_slot3"),
26: 		m_cart4(*this, "stv_slot4"),
27: 		m_rax(*this, "rax"),
28: 		m_eeprom(*this, "eeprom"),
29: 		m_cryptdevice(*this, "315_5881"),
```

### Lines 141-171

```cpp
141: 	// protection specific variables and functions
142: 	uint32_t m_abus_protenable = 0;
143: 	uint32_t m_abus_protkey = 0;
144: 
145: 	u8 m_5838_bank = 0;
146: 	u16 m_5838_control = 2;
147: 	u16 sega5838_source_r(offs_t offset);
148: 	u32 sega5838_r(unsigned bank, u32 mem_mask);
149: 	void sega5838_control_w(offs_t offset, u16 data, u16 mem_mask = 0xffff);
150: 	void sega5838_w(offs_t offset, u32 data, u32 mem_mask = ~0U);
151: 
152: 	uint32_t m_a_bus[4]{};
153: 
154: 	uint32_t common_prot_r(offs_t offset);
155: 	void common_prot_w(offs_t offset, uint32_t data, uint32_t mem_mask = ~0);
156: 
157: 	void install_common_protection();
158: 	void stv_register_protection_savestates();
159: 
160: 	required_device<eeprom_serial_93cxx_device> m_eeprom;
161: 	optional_device<sega_315_5881_crypt_device> m_cryptdevice;
162: 	optional_device<sega_315_5838_comp_device> m_5838crypt;
163: 	optional_device<ticket_dispenser_device> m_hopper;
164: 	required_device<sega_billboard_device> m_billboard;
165: 	optional_device<sega_315_5649_device> m_ioga;
166: 	optional_ioport_array<7> m_ioga_ports;
167: 	required_ioport_array<4> m_ioga_counters;
168: 	optional_ioport_array<5> m_ioga_mahjong[2];
169: 	required_ioport_array<2> m_pdr;
170: 	output_finder<2> m_cc_digits;
171: 	uint16_t crypt_read_callback(uint32_t addr);
```

## 315-5881_crypt.cpp

Source: https://github.com/mamedev/mame/blob/master/src/mame/sega/315-5881_crypt.cpp

Blob SHA: `3d3d403295e780637d9e5cb40a61720d8edeaeb2`

// license:BSD-3-Clause
// copyright-holders:Andreas Naive, Olivier Galibert, David Haywood
/*

### Lines 177-221

```cpp
177: uint16_t sega_315_5881_crypt_device::do_decrypt(uint8_t *&base)
178: {
179: 	if(!enc_ready)
180: 		enc_start();
181: 	if(dec_header & FLAG_COMPRESSED) {
182: 		if (line_buffer_pos == line_buffer_size) // if there's no data left to read..
183: 		{
184: 			if (done_compression == 1)
185: 				enc_start();
186: 
187: 			line_fill();
188: 		}
189: 		base = line_buffer.get() + line_buffer_pos;
190: 		line_buffer_pos += 2;
191: 	} else {
192: 		if(buffer_pos == BUFFER_SIZE)
193: 			enc_fill();
194: 
195: 		base = buffer.get() + buffer_pos;
196: 		buffer_pos += 2;
197: 	}
198: 
199: 	return (base[0] << 8) | base[1];
200: }
201: 
202: void sega_315_5881_crypt_device::set_addr_low(uint16_t data)
203: {
204: 	prot_cur_address = (prot_cur_address & 0xffff0000) | data;
205: 	enc_ready = false;
206: }
207: 
208: void sega_315_5881_crypt_device::set_addr_high(uint16_t data)
209: {
210: 	prot_cur_address = (prot_cur_address & 0x0000ffff) | (data << 16);
211: 	enc_ready = false;
212: 
213: 	buffer_bit = 7;
214: 	buffer_bit2 = 15;
215: }
216: 
217: void sega_315_5881_crypt_device::set_subkey(uint16_t data)
218: {
219: 	subkey = data;
220: 	enc_ready = false;
221: }
```

### Lines 771-849

```cpp
771: uint16_t sega_315_5881_crypt_device::get_decrypted_16()
772: {
773: 	uint16_t enc;
774: 
775: 	enc = m_read(prot_cur_address);
776: 
777: 	uint16_t dec = block_decrypt(key, subkey, prot_cur_address, enc);
778: 	uint16_t res = (dec & 3) | (dec_hist & 0xfffc);
779: 	dec_hist = dec;
780: 
781: 	prot_cur_address ++;
782: 
783: //  printf("get_decrypted_16 %04x\n", res);
784: 
785: 	return res;
786: }
787: 
788: 
789: void sega_315_5881_crypt_device::enc_start()
790: {
791: 	block_pos = 0;
792: 	done_compression = 0;
793: 	buffer_pos = BUFFER_SIZE;
794: 
795: 	if (buffer_bit2 < 14) // if we have remaining bits in the decompression buffer we shouldn't read the next word yet but should instead use the bits we have?? (twcup98 needs this, twsoc98 value is 14 on title screen and expects normal logic)
796: 	{
797: //      printf("buffer_bit2 is %d\n", buffer_bit2);
798: 		dec_header = (buffer2a & 0x0003) << 16;
799: 	}
800: 	else
801: 	{
802: 		dec_hist = 0; // seems to be needed by astrass at least otherwise any call after the first one will be influenced by the one before it.
803: 		dec_header = get_decrypted_16() << 16;
804: 	}
805: 
806: 	dec_header |= get_decrypted_16();
807: 
808: 	// the lower header bits are 2 values that multiply together to get the current stream length
809: 	// in astrass the first block is 0xffff (for a 0x10000 block) followed by 0x3f3f (for a 0x1000 block)
810: 	// etc. after each block a new header must be read, it looks like compressed and uncompressed blocks
811: 	// can be mixed like this, I don't know if the length is src length of decompressed length.
812: 	// deathcox and others confirm format as 0x20000 bit as compressed bit, 0x1ff00 bits as block size 1, 0x000ff bits as block size 2
813: 	// for compressed streams the 'line size' is block size 1.
814: 
815: 	block_numlines = ((dec_header & 0x000000ff) >> 0) + 1;
816: 	int blocky = ((dec_header & 0x0001ff00) >> 8) + 1;
817: 	block_size = block_numlines * blocky;
818: 
819: 	if(dec_header & FLAG_COMPRESSED) {
820: 		line_buffer_size = blocky;
821: 		line_buffer_pos = line_buffer_size;
822: 		buffer_bit = 7;
823: 		buffer_bit2 = 15;
824: 	}
825: 
826: 	enc_ready = true;
827: }
828: 
829: void sega_315_5881_crypt_device::enc_fill()
830: {
831: 	assert(buffer_pos == BUFFER_SIZE);
832: 	for(int i = 0; i != BUFFER_SIZE; i+=2) {
833: 		uint16_t val = get_decrypted_16();
834: 		buffer[i] = val;
835: 		buffer[i+1] = val >> 8;
836: 		block_pos+=2;
837: 
838: 		if (!(dec_header & FLAG_COMPRESSED))
839: 		{
840: 			if (block_pos == block_size)
841: 			{
842: 				// if we reach the size specified we need to read a new header
843: 				// todo: for compressed blocks this depends on OUTPUT size, not input size, so things get messy
844: 
845: 				enc_start();
846: 			}
847: 		}
848: 	}
849: 	buffer_pos = 0;
```

## sat_console.cpp

Source: https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/sat_console.cpp

Blob SHA: `7e79a592ebaf907540abf0dd5ac1bc732dd72a89`

// license:LGPL-2.1+
// copyright-holders:David Haywood, Angelo Salese, Olivier Galibert, Mariusz Wojcieszek, R. Belmont
/**************************************************************************************************

### Lines 549-599

```cpp
549: void sat_console_state::saturn_mem(address_map &map)
550: {
551: 	map(0x00000000, 0x0007ffff).rom().mirror(0x20000000).region("bios", 0).nopw(); // bios
552: 	map(0x00100000, 0x0010007f).mirror(0x2007ff80).m(m_smpc_hle, FUNC(smpc_hle_device::io_map));
553: 	map(0x00180000, 0x0018ffff).rw(FUNC(sat_console_state::backupram_r), FUNC(sat_console_state::backupram_w)).share("share1");
554: 	map(0x00200000, 0x002fffff).ram().mirror(0x20100000).share("workram_l");
555: 	map(0x00400000, 0x00400001).lr16(NAME([this] (offs_t offset, u16 mem_mask) {
556: 		// avoid trying to test an unknown device in A-Bus CS2 area with -bios 1
557: 		// https://github.com/mamedev/mame/issues/15891#issuecomment-5319402851
558: 		logerror("Unknown read ID at %08x & %08x\n", offset * 2 + 0x00400000, mem_mask);
559: 		return 0xffff;
560: 	}));
561: 	map(0x01000000, 0x017fffff).w("dcc", FUNC(saturn_dcc_device::minit_w));
562: 	map(0x01800000, 0x01ffffff).w("dcc", FUNC(saturn_dcc_device::sinit_w));
563: //  map(0x02000000, 0x023fffff).rom().mirror(0x20000000); // Cartridge area
564: //  map(0x02400000, 0x027fffff).ram(); // External Data RAM area
565: //  map(0x04000000, 0x047fffff).ram(); // External Battery RAM area
566: 	map(0x04ffffff, 0x04ffffff).r(FUNC(sat_console_state::saturn_cart_type_r));
567: 	map(0x05000000, 0x057fffff).r(FUNC(sat_console_state::abus_dummy_r));
568: 	map(0x05800000, 0x0589ffff).m(m_saturn_cd_hle, FUNC(saturn_cd_hle_device::amap));
569: 	/* Sound */
570: 	map(0x05a00000, 0x05a7ffff).rw(FUNC(sat_console_state::soundram_r), FUNC(sat_console_state::soundram_w));
571: 	map(0x05b00000, 0x05b00fff).rw(m_scsp, FUNC(scsp_device::read), FUNC(scsp_device::write));
572: 	/* VDP1 */
573: 	map(0x05c00000, 0x05c7ffff).rw(FUNC(sat_console_state::vdp1_vram_r), FUNC(sat_console_state::vdp1_vram_w));
574: 	map(0x05c80000, 0x05cbffff).rw(FUNC(sat_console_state::vdp1_framebuffer0_r), FUNC(sat_console_state::vdp1_framebuffer0_w));
575: 	map(0x05d00000, 0x05d0001f).rw(FUNC(sat_console_state::vdp1_regs_r), FUNC(sat_console_state::vdp1_regs_w));
576: 	/* VDP2 */
577: 	map(0x05e00000, 0x05e7ffff).mirror(0x80000).rw(FUNC(sat_console_state::vdp2_vram_r), FUNC(sat_console_state::vdp2_vram_w));
578: 	map(0x05f00000, 0x05f7ffff).rw(FUNC(sat_console_state::vdp2_cram_r), FUNC(sat_console_state::vdp2_cram_w));
579: 	map(0x05f80000, 0x05fbffff).rw(FUNC(sat_console_state::vdp2_regs_r), FUNC(sat_console_state::vdp2_regs_w));
580: 	map(0x05f80000, 0x05fbffff).m(m_vdp2, FUNC(saturn_vdp2_device::regs_map));
581: 	/* SCU */
582: 	map(0x05fe0000, 0x05fe00cf).m(m_scu, FUNC(saturn_scu_device::regs_map));
583: 
584: 	map(0x06000000, 0x060fffff).ram().mirror(0x21f00000).share("workram_h");
585: 	map(0x40000000, 0x46ffffff).nopw(); // associative purge page
586: 	map(0x60000000, 0x600003ff).nopw(); // cache address array
587: 	map(0xc0000000, 0xc0000fff).ram(); // cache data array, Dragon Ball Z sprites relies on this
588: }
589: 
590: // NOTE: waitstate weights should be +2/+1, going +2 for both r/w kills BIOS startup sound already.
591: void sat_console_state::sound_mem(address_map &map)
592: {
593: 	map(0x000000, 0x0fffff).before_delay(NAME([](offs_t) { return 1; })).ram().share("sound_ram");
594: 	map(0x100000, 0x100fff).before_delay(NAME([](offs_t) { return 1; })).rw(m_scsp, FUNC(scsp_device::read), FUNC(scsp_device::write));
595: }
596: 
597: void sat_console_state::scsp_mem(address_map &map)
598: {
599: 	map(0x000000, 0x0fffff).ram().share("sound_ram");
```

### Lines 809-829

```cpp
809: void sat_console_state::saturn(machine_config &config)
810: {
811: 	/* basic machine hardware */
812: 	SH7604(config, m_maincpu, MASTER_CLOCK_352 / 2); // 28.6364 MHz
813: 	m_maincpu->set_addrmap(AS_PROGRAM, &sat_console_state::saturn_mem);
814: 	m_maincpu->set_is_slave(0);
815: 	m_maincpu->set_irq_acknowledge_callback(m_scu, FUNC(saturn_scu_device::irq_ack_cb));
816: 	TIMER(config, "scantimer").configure_scanline(FUNC(sat_console_state::saturn_scanline), "screen", 0, 1);
817: 
818: 	SH7604(config, m_slave, MASTER_CLOCK_352 / 2); // 28.6364 MHz
819: 	m_slave->set_addrmap(AS_PROGRAM, &sat_console_state::saturn_mem);
820: 	m_slave->set_is_slave(1);
821: 	m_slave->set_irq_acknowledge_callback(m_dcc, FUNC(saturn_dcc_device::irq_ack_cb));
822: 
823: 	SATURN_DCC(config, m_dcc, MASTER_CLOCK_352);
824: 	m_dcc->set_master_cpu(m_maincpu);
825: 	m_dcc->set_slave_cpu(m_slave);
826: 
827: 	M68000(config, m_audiocpu, 11289600); //256 x 44100 Hz = 11.2896 MHz
828: 	m_audiocpu->set_addrmap(AS_PROGRAM, &sat_console_state::sound_mem);
829: 	m_audiocpu->reset_cb().set(FUNC(sat_console_state::m68k_reset_callback));
```

### Lines 847-862

```cpp
847: //  SMPC MCU, running at 4 MHz (+ custom RTC device that runs at 32.768 KHz)
848: 	SMPC_HLE(config, m_smpc_hle, XTAL(4'000'000));
849: 	m_smpc_hle->set_screen_tag("screen");
850: 	m_smpc_hle->set_control_port_tags("ctrl1", "ctrl2");
851: 	m_smpc_hle->pdr1_in_handler().set(FUNC(sat_console_state::saturn_pdr1_direct_r));
852: 	m_smpc_hle->pdr2_in_handler().set(FUNC(sat_console_state::saturn_pdr2_direct_r));
853: 	m_smpc_hle->pdr1_out_handler().set(FUNC(sat_console_state::saturn_pdr1_direct_w));
854: 	m_smpc_hle->pdr2_out_handler().set(FUNC(sat_console_state::saturn_pdr2_direct_w));
855: 	m_smpc_hle->master_reset_handler().set(FUNC(sat_console_state::master_sh2_reset_w));
856: 	m_smpc_hle->master_nmi_handler().set(FUNC(sat_console_state::master_sh2_nmi_w));
857: 	m_smpc_hle->slave_reset_handler().set(FUNC(sat_console_state::slave_sh2_reset_w));
858: 	m_smpc_hle->sound_reset_handler().set(FUNC(sat_console_state::sound_68k_reset_w));
859: 	m_smpc_hle->system_reset_handler().set(FUNC(sat_console_state::system_reset_w));
860: 	m_smpc_hle->system_halt_handler().set(FUNC(sat_console_state::system_halt_w));
861: 	m_smpc_hle->dot_select_handler().set(FUNC(sat_console_state::dot_select_w));
862: 	m_smpc_hle->interrupt_handler().set(m_scu, FUNC(saturn_scu_device::smpc_irq_w));
```

### Lines 887-899

```cpp
887: 	SCSP(config, m_scsp, 8467200*8/3); // 8.4672 MHz EXTCLK * 8 / 3 = 22.5792 MHz
888: 	m_scsp->set_addrmap(0, &sat_console_state::scsp_mem);
889: 	m_scsp->irq_cb().set(FUNC(sat_console_state::scsp_irq));
890: 	m_scsp->main_irq_cb().set(m_scu, FUNC(saturn_scu_device::sound_req_w));
891: 	m_scsp->add_route(0, "speaker", 1.0, 0);
892: 	m_scsp->add_route(1, "speaker", 1.0, 1);
893: 
894: 	SATURN_CD_HLE(config, m_saturn_cd_hle);
895: 	m_saturn_cd_hle->add_route(0, "scsp", 1.0, 0);
896: 	m_saturn_cd_hle->add_route(1, "scsp", 1.0, 1);
897: 
898: 	SATURN_CONTROL_PORT(config, "ctrl1", saturn_controls, "joypad");
899: 	SATURN_CONTROL_PORT(config, "ctrl2", saturn_controls, "joypad");
```

## saturn_scu.cpp

Source: https://github.com/mamedev/mame/blob/master/src/mame/sega/saturn_scu.cpp

Blob SHA: `78d3c3faa941400a97e26498b5cefae99ef234b2`

// license:BSD-3-Clause
// copyright-holders:Angelo Salese
/**************************************************************************************************

### Lines 26-28

```cpp
26: A-Bus: $0200'0000 - $058f'ffff
27: B-Bus: $0590'0000 - $05ff'ffff
28: C-Bus: $0600'0000 - $07ff'ffff (Work RAM-H, mirrored)
```

### Lines 70-96

```cpp
70: void saturn_scu_device::dma_map(address_map &map)
71: {
72: 	map(0x00, 0x03).lrw32(
73: 		NAME([this] (offs_t offset) {
74: 			return m_dma[Level].src;
75: 		}),
76: 		NAME([this] (offs_t offset, u32 data, u32 mem_mask) {
77: 			COMBINE_DATA(&m_dma[Level].src);
78: 			m_dma[Level].src &= 0x27ff'ffff;
79: 		})
80: 	);
81: 	map(0x04, 0x07).lrw32(
82: 		NAME([this] (offs_t offset) {
83: 			return m_dma[Level].dst;
84: 		}),
85: 		NAME([this] (offs_t offset, u32 data, u32 mem_mask) {
86: 			COMBINE_DATA(&m_dma[Level].dst);
87: 			m_dma[Level].dst &= 0x27ff'ffff;
88: 		})
89: 	);
90: 	map(0x08, 0x0b).lrw32(
91: 		NAME([this] (offs_t offset) {
92: 			return m_dma[Level].size;
93: 		}),
94: 		NAME([this] (offs_t offset, u32 data, u32 mem_mask) {
95: 			COMBINE_DATA(&m_dma[Level].size);
96: 			m_dma[Level].size &= ((Level == 0) ? 0x000fffff : 0xfff);
```

### Lines 476-490

```cpp
476: 	auto const [src_flags, src_penalty] = get_address_flags(m_dma[level].src, false);
477: 	auto const [dst_flags, dst_penalty] = get_address_flags(m_dma[level].dst, true);
478: 
479: //  printf("%04x %04x\n", src_flags, dst_flags);
480: 
481: 	// check if params are well formed:
482: 	// - can't transfer from BIOS, Work RAM L, backup RAM (gamebas, wc98, batmanfu)
483: 	// - SCU also can't do same bus transfers
484: 	if(src_flags == 0 || dst_flags == 0 || (src_flags & 0x0300) == (dst_flags & 0x0300))
485: 	{
486: 		LOG("DMA%d illegal setup (ignored): R %08x W %08x\n", level, m_dma[level].src, m_dma[level].dst);
487: 		m_ist |= IST_DMAILL;
488: 		test_pending_irqs();
489: 		return;
490: 	}
```

### Lines 642-664

```cpp
642: 		if (m_dma[level].mode & DMA_MODE_INDIRECT)
643: 		{
644: 			if (m_dma[level].indirect_fetch_phase)
645: 			{
646: 				u32 indirect_src, indirect_dst, indirect_size;
647: 				indirect_size = m_hostspace->read_dword(m_dma[level].index);
648: 				indirect_dst  = m_hostspace->read_dword(m_dma[level].index + 4);
649: 				indirect_src  = m_hostspace->read_dword(m_dma[level].index + 8);
650: 				m_dma[level].indirect_end_flag = BIT(indirect_src, 31);
651: 
652: 				LOGMASKED(LOG_DMA_INDIRECT, "DMA%d indirect entry %08x: R %08x W %08x C %08x %s\n",
653: 					level, m_dma[level].index, indirect_src, indirect_dst, indirect_size,
654: 					m_dma[level].indirect_end_flag ? "END" : "");
655: 
656: 				auto const [src_flags, src_penalty] = get_address_flags(indirect_src, false);
657: 				auto const [dst_flags, dst_penalty] = get_address_flags(indirect_dst, true);
658: 
659: 				m_dma[level].bbus_sound_access = src_flags == B_BUS_SCSP || dst_flags == B_BUS_SCSP;
660: 
661: 				m_dma[level].live_src = indirect_src & 0x07ff'ffff;
662: 				m_dma[level].live_dst = indirect_dst & 0x07ff'ffff;
663: 				//TODO: why guardherj sets up a 0x23000 transfer for the FMV?
664: 				m_dma[level].live_size = indirect_size & ((level == 0) ? 0xf'ffff : 0x3'ffff);
```

## 315_5649.cpp

Source: https://github.com/mamedev/mame/blob/master/src/mame/sega/315_5649.cpp

Blob SHA: `b9e47f01cb2025baa728485b337617d06102c4d2`

// license: BSD-3-Clause
// copyright-holders: Dirk Best
/***************************************************************************

### Lines 77-107

```cpp
77: uint8_t sega_315_5649_device::read(offs_t offset)
78: {
79: 	uint8_t data = 0xff;
80: 
81: 	switch (offset)
82: 	{
83: 	// port a to g
84: 	case 0x06:
85: 		if (m_mode & 0x80) // port G counter mode - 4x 16bit counters, auto-increments
86: 		{
87: 			data = m_cnt_cb[(m_port_value[6] >> 1) & 3](0) >> (((m_port_value[6] & 1) ^ 1) * 8);
88: 			if (!machine().side_effects_disabled())
89: 				m_port_value[6] = (m_port_value[6] & 0xf8) | ((m_port_value[6] + 1) & 7);
90: 			break;
91: 		}
92: 		[[fallthrough]];
93: 	case 0x00:
94: 	case 0x01:
95: 	case 0x02:
96: 	case 0x03:
97: 	case 0x04:
98: 	case 0x05:
99: 		if (BIT(m_port_config, offset))
100: 			data = m_in_port_cb[offset](0);
101: 		else
102: 			data = m_port_value[offset];
103: 		break;
104: 
105: 	// RS-422 channel 1/2 input
106: 	case 0x0b: data = m_serial_rd_cb[0](0); break;
107: 	case 0x0c: data = m_serial_rd_cb[1](0); break;
```

### Lines 135-158

```cpp
135: void sega_315_5649_device::write(offs_t offset, uint8_t data)
136: {
137: 	LOG("WR %02x = %02x\n", offset, data);
138: 
139: 	switch (offset)
140: 	{
141: 	// port a-g
142: 	case 0x00:
143: 	case 0x01:
144: 	case 0x02:
145: 	case 0x03:
146: 	case 0x04:
147: 	case 0x05:
148: 	case 0x06:  // when in counter mode, bit 7 - 0 reset counters (not implemented)
149: 		m_port_value[offset] = data;
150: 		m_out_port_cb[offset](data);
151: 		break;
152: 
153: 	// port direction register (0 = output, 1 = input)
154: 	case 0x08: m_port_config = data; break;
155: 
156: 	// RS-422 channel 1/2 output
157: 	case 0x09: m_serial_wr_cb[0](data); break;
158: 	case 0x0a: m_serial_wr_cb[1](data); break;
```

