#include "rclcpp/rclcpp.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "std_msgs/msg/bool.hpp"

using namespace std::chrono_literals;

class SafetyWatchdog : public rclcpp::Node {
public:
    SafetyWatchdog() : Node("safety_watchdog"), emergency_state_(false) {
        // Parâmetro de Segurança
        this->declare_parameter("timeout_ms", 500);
        int timeout_ms = this->get_parameter("timeout_ms").as_int();

        // QoS Padrão (Reliable)
        sub_cmd_ = this->create_subscription<geometry_msgs::msg::Twist>(
            "/cmd_vel", 10, std::bind(&SafetyWatchdog::cmd_callback, this, std::placeholders::_1));

        pub_estop_ = this->create_publisher<std_msgs::msg::Bool>("/emergency_stop", 10);
        pub_cmd_override_ = this->create_publisher<geometry_msgs::msg::Twist>("/cmd_vel", 10);

        last_msg_time_ = this->now();

        // Timer de auditoria a 10Hz (100ms)
        timer_ = this->create_wall_timer(
            100ms, std::bind(&SafetyWatchdog::audit_health, this));

        RCLCPP_INFO(this->get_logger(), "Watchdog C++ Armado. Threshold de Timeout: %d ms", timeout_ms);
    }

private:
    void cmd_callback(const geometry_msgs::msg::Twist::SharedPtr msg) {
        (void)msg; // Anula o aviso de variável não utilizada
        last_msg_time_ = this->now();
        
        if (emergency_state_) {
            RCLCPP_INFO(this->get_logger(), "Sinal de controle restabelecido. Desarmando E-STOP.");
            emergency_state_ = false;
            publish_estop_state();
        }
    }

    void audit_health() {
        auto now = this->now();
        double elapsed = (now - last_msg_time_).seconds();
        double timeout_sec = this->get_parameter("timeout_ms").as_int() / 1000.0;

        if (elapsed > timeout_sec && !emergency_state_) {
            emergency_state_ = true;
            RCLCPP_ERROR(this->get_logger(), "CRITICO: Perda de telemetria detectada (%.2f s). Acionando E-STOP!", elapsed);
        }

        if (emergency_state_) {
            publish_estop_state();
            lock_kinematics();
        }
    }

    void publish_estop_state() {
        auto msg = std_msgs::msg::Bool();
        msg.data = emergency_state_;
        pub_estop_->publish(msg);
    }

    void lock_kinematics() {
        auto stop_msg = geometry_msgs::msg::Twist();
        stop_msg.linear.x = 0.0;
        stop_msg.linear.y = 0.0;
        stop_msg.angular.z = 0.0;
        pub_cmd_override_->publish(stop_msg);
    }

    bool emergency_state_;
    rclcpp::Time last_msg_time_;
    rclcpp::Subscription<geometry_msgs::msg::Twist>::SharedPtr sub_cmd_;
    rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr pub_estop_;
    rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr pub_cmd_override_;
    rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char * argv[]) {
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<SafetyWatchdog>());
    rclcpp::shutdown();
    return 0;
}