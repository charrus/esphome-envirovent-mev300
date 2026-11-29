"""Host harness for actual public YAML action tree/callbacks, not a protocol encoder.
All synthetic arrays exist only in host memory and cannot be sent to hardware.
Requires g++ and PyYAML. No private fixtures, network, ESPHome device or SDR.
"""
from pathlib import Path
import subprocess
import tempfile
from test_public import package

d = package()

def render(actions):
    result = ''
    for action in actions:
        if 'lambda' in action:
            result += action['lambda'] + '\n'
        elif 'if' in action:
            v = action['if']
            result += 'if ([&](){' + v['condition']['lambda'] + '}()) {\n'
            result += render(v['then']) + '} else {\n' + render(v.get('else', [])) + '}\n'
        elif 'delay' in action:
            v = action['delay']
            result += 'delay_ms(' + (str(int(v[:-2])) if v.endswith('ms') else '[&](){' + v + '}()') + ');\n'
        elif 'remote_transmitter.transmit_raw' in action:
            result += 'transmit();\n'
        elif 'logger.log' not in action:
            raise AssertionError('Unhandled action: ' + repr(action))
    return result

source = r'''
#include <cassert>
#include <cstdint>
#include <string>
#include <vector>
#include <optional>
#include <iostream>
#include <cstdlib>
#define id(x) x
#define ESP_LOGI(...) do{}while(0)
#define ESP_LOGW(...) do{}while(0)
uint32_t now_us=20000000U;
uint32_t micros(){return now_us;}
uint32_t millis(){return now_us/1000U;}
struct Sensor {std::string value; void publish_state(const char *v){value=v;}};
Sensor envirovent_fan_speed,envirovent_last_observation,envirovent_control_result;
namespace cc1101 {enum class Modulation {MODULATION_2_FSK};}
struct Radio {
 bool tx=false; float rate=2409.64;
 void set_idle(){tx=false;} void set_symbol_rate(float r){rate=r;}
 void set_frequency(float){} void set_fsk_deviation(float){}
 void set_filter_bandwidth(float){} void set_manchester(bool){}
 void set_modulation_type(cc1101::Modulation){}
 void begin_rx(){tx=false;} void begin_tx(){tx=true;}
} radio;
struct Pin {void turn_on(){} void turn_off(){}} antenna_sw0,antenna_sw1;
struct Tx {void set_non_blocking(bool){} void digital_write(bool){}} rf_tx;
struct Profile {void execute(bool,float){radio.set_idle();radio.set_symbol_rate(2409.64);radio.begin_rx();}} set_rf_profile;
bool commands_enabled=true;
'''
for g in d['globals']:
    value = g['initial_value']
    if g['id'] == 'mev_expected_suffix':
        value = '0x12345U'  # Arbitrary synthetic suffix, never an observed identity.
    if g['id'] == 'mev_request_pulses':
        value = '{}'
    source += g['type'] + ' ' + g['id'] + '=' + value + ';\n'
source += 'void receive(const std::vector<int32_t>& x){\n' + d['remote_receiver'][0]['on_raw']['then'][0]['lambda'] + '}\n'
for callback in ('on_transmit', 'on_complete'):
    source += 'void ' + callback + '(){\n' + render(d['remote_transmitter'][0][callback]['then']) + '}\n'
source += r'''
std::vector<uint32_t> times;
int scenario=0,target_value=2;
bool query_injected=false,selection_injected=false,stalled=false;
void transmit(){
 assert(!radio.tx);on_transmit();assert(radio.tx&&radio.rate==40000.0f);
 times.push_back(micros()); now_us+=65000U;
 on_complete();assert(!radio.tx&&radio.rate==2409.64f);
}
// Construct Manchester candidate chips from public field hypotheses only.
// No captured word, paired identity, or private waveform is stored in this test.
std::vector<int32_t> synthetic(int state,bool partial=false,bool wrong_suffix=false,int bias=0){
 uint64_t w=(uint64_t(0x00FF)<<36)|(uint64_t(state)<<20)|uint64_t(wrong_suffix?0x54321:0x12345);
 std::vector<int> chips;
 if(!partial)for(int j=0;j<47;++j)chips.push_back((j/2)&1);
 for(int bit=51;bit>=0;--bit){int a=((w>>bit)&1)?0:1;chips.push_back(a);chips.push_back(1-a);}
 std::vector<int32_t> raw;
 if(partial){for(int j=0;j<12;++j)raw.push_back(j%2?-830:830);raw.push_back(3000);raw.push_back(-3000);}
 for(size_t i=0;i<chips.size();){size_t j=i+1;while(j<chips.size()&&chips[j]==chips[i])++j;
 int width=int(j-i)*415;raw.push_back(chips[i]?width-bias:-width-bias);i=j;}
 return raw;
}
void delay_ms(uint32_t ms){
 uint32_t end=now_us+ms*1000U;
 if(!query_injected&&envirovent_selection_phase==1&&envirovent_train_active&&envirovent_train_frames==2&&scenario!=0){
   query_injected=true;now_us+=80000;
   int state=scenario==2?target_value:3-target_value;
   receive(synthetic(state,scenario==3));
 }
 if(!selection_injected&&envirovent_selection_phase==2&&envirovent_train_active&&envirovent_train_frames==2&&scenario!=4){
   selection_injected=true;now_us+=80000;receive(synthetic(target_value,scenario==13));
 }
 now_us=end;
 if(scenario==5&&!stalled&&envirovent_selection_query_state&&!envirovent_train_active){now_us+=400000;stalled=true;}
}
'''
control = next(s for s in d['script'] if s['id'] == 'envirovent_set_speed')
source += 'void run_selection(int target){\n' + render(control['then']).replace('${mev_commands_enabled}', 'commands_enabled') + '}\n'
source += 'std::optional<std::string> initial_state(){' + d['select'][0]['lambda'] + '}\n'
source += r'''
int main(int argc,char**argv){
 scenario=argc>1?std::atoi(argv[1]):0;
 assert(!initial_state().has_value());assert(times.empty());assert(envirovent_fan_speed.value.empty());
 // Alternating synthetic 100-pulse guard input is deliberately NOT a protocol request.
 for(int i=0;i<100;++i)mev_request_pulses.push_back(i%2?-830:830);
 envirovent_test_count=100;
 if(scenario==6)target_value=0;
 if(scenario==7)envirovent_selection_active=true;
 if(scenario==8)rf_tx_busy=true;
 if(scenario==9)envirovent_test_last_ms=millis()-1000U;
 if(scenario==10)target_value=1;
 if(scenario==11)commands_enabled=false;
 if(scenario==12)mev_request_pulses={415,-415};
 if(scenario==14)mev_expected_suffix=0;
 if(scenario==15)envirovent_train_active=true;
 if(scenario==16)envirovent_test_count=UINT32_MAX-1U;
 if(scenario==17)mev_request_pulses[0]=-830;
 if(scenario==18)mev_request_pulses[1]=830;
 if(scenario==19)mev_request_pulses[0]=INT32_MIN;
 if(scenario==20)mev_expected_suffix=0x100000U;
 if(scenario==21)mev_request_pulses.resize(513,415);
 uint32_t start=envirovent_test_count;
 run_selection(target_value);
 bool blocked=(scenario>=6&&scenario<=9)||scenario==11||scenario==12||(scenario>=14&&scenario!=16);
 if(blocked){assert(times.empty());assert(envirovent_control_result.value.find("Blocked")==0);}
 else{
  assert(times.size()<=4);assert(uint32_t(envirovent_test_count-start)==times.size());
  assert(!envirovent_selection_active&&!envirovent_train_active&&!rf_tx_busy&&!radio.tx);
  if(scenario==1||scenario==10||scenario==16){
   assert(times.size()==4);assert(envirovent_control_result.value==(target_value==1?"Confirmed Slow":"Confirmed Boost"));
   uint32_t gap=times[2]-envirovent_selection_query_reply_us;assert(gap>=749000&&gap<=751000);
  }
  if(scenario==0||scenario==2||scenario==3||scenario==5)assert(times.size()==2);
  if(scenario==0||scenario==3)assert(envirovent_fan_speed.value.empty());
  if(scenario==4||scenario==13)assert(envirovent_control_result.value.find("Unconfirmed")==0);
  size_t count=times.size();run_selection(target_value);assert(times.size()==count);
 }
 // Decoder runs on independently generated data; only strict candidates publish speed.
 mev_expected_suffix=0x12345U;envirovent_radio_active=true;envirovent_selection_active=false;
 receive(synthetic(1));assert(envirovent_fan_speed.value=="Slow");
 receive(synthetic(2,true));assert(envirovent_fan_speed.value=="Slow");
 envirovent_request_pending=true;envirovent_request_at_ms=millis();
 receive(synthetic(2,true));assert(envirovent_fan_speed.value=="Slow");
 assert(envirovent_last_observation.value.find("partial")!=std::string::npos);
 receive(synthetic(2,false,true));assert(envirovent_fan_speed.value=="Slow");
 receive(synthetic(2));assert(envirovent_fan_speed.value=="Boost");
 receive(synthetic(1,false,false,120));assert(envirovent_fan_speed.value=="Slow");
 std::cout<<"PASS scenario="<<scenario<<" transmissions="<<times.size()<<" (host only)\n";
}
'''
with tempfile.TemporaryDirectory(prefix='mev300-host-') as directory:
    cpp = Path(directory) / 'checks.cpp'
    binary = Path(directory) / 'checks'
    cpp.write_text(source)
    subprocess.run(['g++', '-std=c++17', '-O2', str(cpp), '-o', str(binary)], check=True)
    for scenario in range(22):
        subprocess.run([str(binary), str(scenario)], check=True)
print('PASS actual YAML control/callback C++: 22 scenarios; synthetic decoder checks; empty startup')
